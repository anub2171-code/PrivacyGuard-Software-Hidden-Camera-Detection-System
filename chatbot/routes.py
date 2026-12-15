"""
chatbot/routes.py
Routes for the PrivacyGuard AI Chatbot page, message API, and per-user history management.
"""

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from chatbot.gemini_assistant import SUGGESTED_QUESTIONS, ask_privacyguard_ai
from database.models import ChatMessage, db

chatbot_bp = Blueprint("chatbot", __name__)


@chatbot_bp.route("/chatbot")
@login_required
def chatbot_page():
    """Render the dedicated AI Chatbot page with the user's persisted history."""
    messages = (
        ChatMessage.query.filter_by(user_id=current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return render_template(
        "chatbot.html",
        messages=messages,
        suggested_questions=SUGGESTED_QUESTIONS,
    )


@chatbot_bp.route("/api/chatbot/ask", methods=["POST"])
@login_required
def chatbot_ask():
    """Process a user question using real Gemini API and persist conversation."""
    payload = request.get_json(silent=True) or {}
    user_text = (payload.get("message") or "").strip()
    if not user_text:
        return jsonify({"error": "Message cannot be empty."}), 400

    lang = current_user.preferred_language or "en"

    prior_msgs = (
        ChatMessage.query.filter_by(user_id=current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "message": m.message} for m in prior_msgs]

    try:
        reply_text = ask_privacyguard_ai(
            api_key=current_app.config.get("GEMINI_API_KEY", ""),
            model_name=current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash"),
            user_message=user_text,
            history=history,
            language=lang,
        )
    except ValueError as cfg_err:
        return jsonify({"error": str(cfg_err)}), 503
    except Exception as exc:
        return jsonify({"error": f"AI service error: {str(exc)}"}), 502

    user_row = ChatMessage(
        user_id=current_user.id, role="user", message=user_text, language=lang
    )
    bot_row = ChatMessage(
        user_id=current_user.id, role="assistant", message=reply_text, language=lang
    )
    db.session.add(user_row)
    db.session.add(bot_row)
    db.session.commit()

    return jsonify({"reply": reply_text})


@chatbot_bp.route("/api/chatbot/clear", methods=["POST"])
@login_required
def chatbot_clear():
    """Clear conversation history for the current logged-in user only."""
    ChatMessage.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    return jsonify({"status": "cleared"})
