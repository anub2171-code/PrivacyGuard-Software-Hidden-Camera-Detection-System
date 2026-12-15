/**
 * frontend/static/js/chatbot.js
 * Handles conversational AI Chatbot UI and suggested starter prompts.
 */

(function () {
  const chatBox = document.getElementById("chat-history-box");
  const form = document.getElementById("chatbot-form");
  const input = document.getElementById("chatbot-input");
  const clearBtn = document.getElementById("btn-clear-chat");

  if (!chatBox || !form || !input) return;

  chatBox.scrollTop = chatBox.scrollHeight;

  function appendMessage(role, text) {
    const div = document.createElement("div");
    div.className = "chat-msg " + role;
    div.textContent = text;
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  async function sendQuestion(messageText) {
    if (!messageText.trim()) return;
    appendMessage("user", messageText);
    input.value = "";
    input.disabled = true;

    try {
      const res = await fetch("/api/chatbot/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: messageText }),
      });
      const data = await res.json();
      if (!res.ok) {
        appendMessage("assistant", "Error: " + (data.error || "Unable to get AI response."));
      } else {
        appendMessage("assistant", data.reply);
      }
    } catch (err) {
      appendMessage("assistant", "Network error: " + err.message);
    } finally {
      input.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    sendQuestion(input.value);
  });

  document.querySelectorAll(".suggested-q-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      sendQuestion(btn.getAttribute("data-question") || btn.textContent);
    });
  });

  if (clearBtn) {
    clearBtn.addEventListener("click", async () => {
      await fetch("/api/chatbot/clear", { method: "POST" });
      chatBox.innerHTML = "";
    });
  }
})();
