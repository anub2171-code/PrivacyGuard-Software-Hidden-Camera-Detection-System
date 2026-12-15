/**
 * frontend/static/js/connectivity.js
 * Automatic Online / Offline Mode Detection & Smooth Switching.
 * Monitors navigator.onLine and verifies backend reachability without losing scan state.
 */

window.PrivacyGuardConnectivity = (function () {
  let currentMode = navigator.onLine ? "online" : "offline";
  const listeners = [];

  function updateUI(mode) {
    currentMode = mode;
    const badge = document.getElementById("global-mode-indicator");
    const textEl = document.getElementById("global-mode-text");
    if (badge && textEl) {
      badge.classList.remove("online", "offline");
      badge.classList.add(mode);
      textEl.textContent = mode === "online" ? "Online Mode" : "Offline Mode";
    }
    listeners.forEach((cb) => {
      try {
        cb(mode);
      } catch (e) {
        console.error(e);
      }
    });
  }

  async function checkConnectivity() {
    if (!navigator.onLine) {
      updateUI("offline");
      return "offline";
    }
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 3500);
      const res = await fetch("/api/connectivity-check", {
        method: "GET",
        cache: "no-store",
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (res.ok) {
        updateUI("online");
        return "online";
      }
    } catch (_err) {
      // Server unreachable or offline
    }
    updateUI("offline");
    return "offline";
  }

  window.addEventListener("online", () => {
    checkConnectivity();
  });

  window.addEventListener("offline", () => {
    updateUI("offline");
  });

  document.addEventListener("DOMContentLoaded", () => {
    checkConnectivity();
    setInterval(checkConnectivity, 12000);
  });

  return {
    getMode: () => currentMode,
    checkNow: checkConnectivity,
    onChange: (cb) => listeners.push(cb),
  };
})();
