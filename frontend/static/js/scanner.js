/**
 * frontend/static/js/scanner.js
 * Controls Live Continuous Scanning, Flashlight (Torch), Lens Reflection,
 * Infrared Inspection, Dark-Room Low-Light adjustments, Multi-Image Upload,
 * Direct Camera Photo Capture, and Offline Client-Side Fallback Analysis.
 */

(function () {
  const videoEl = document.getElementById("scanner-video");
  const overlayCanvas = document.getElementById("scanner-overlay");
  const modeSelect = document.getElementById("inspection-mode-select");
  const lightingSelect = document.getElementById("lighting-select");
  const brightnessInput = document.getElementById("brightness-range");
  const contrastInput = document.getElementById("contrast-range");
  const locationInput = document.getElementById("scan-location-input");
  const aiAssistCheckbox = document.getElementById("use-ai-checkbox");

  const startBtn = document.getElementById("btn-start-scan");
  const pauseBtn = document.getElementById("btn-pause-scan");
  const stopBtn = document.getElementById("btn-stop-scan");
  const torchBtn = document.getElementById("btn-toggle-torch");
  const captureFrameBtn = document.getElementById("btn-capture-frame");

  const liveResultsList = document.getElementById("live-detections-list");
  const finalStatusBox = document.getElementById("scanner-final-status");

  let mediaStream = null;
  let scanningActive = false;
  let scanningPaused = false;
  let scanIntervalId = null;
  let torchEnabled = false;
  let collectedDetections = [];
  let offlineCapturedFiles = [];

  // Offline client-side pixel fallback if server is unreachable during offline scan
  function runLocalCanvasFallback(ctx, width, height, mode) {
    const imgData = ctx.getImageData(0, 0, width, height);
    const data = imgData.data;
    const detections = [];
    let brightPixels = 0;
    let irVioletPixels = 0;

    for (let i = 0; i < data.length; i += 16) {
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];
      if (r > 235 && g > 235 && b > 235) brightPixels++;
      if (r > 170 && b > 170 && g < 120) irVioletPixels++;
    }

    if (mode === "infrared" && irVioletPixels > 12) {
      detections.push({
        label: "Offline IR Spectrum Hotspot",
        method: "offline_local_canvas",
        confidence: 72.0,
        bbox: [Math.floor(width * 0.35), Math.floor(height * 0.35), 80, 80],
        details: "Local browser IR pixel inspection detected violet/IR emission bloom.",
      });
    } else if (mode === "lens_reflection" && brightPixels > 18 && brightPixels < 250) {
      detections.push({
        label: "Offline Specular Reflection Cluster",
        method: "offline_local_canvas",
        confidence: 66.0,
        bbox: [Math.floor(width * 0.4), Math.floor(height * 0.4), 60, 60],
        details: "Local reflection filter observed compact bright specular spots.",
      });
    }
    return detections;
  }

  function applyVideoFilters() {
    if (!videoEl) return;
    const b = brightnessInput ? brightnessInput.value : 1;
    const c = contrastInput ? contrastInput.value : 1;
    videoEl.style.filter = `brightness(${b}) contrast(${c})`;
  }

  if (brightnessInput) brightnessInput.addEventListener("input", applyVideoFilters);
  if (contrastInput) contrastInput.addEventListener("input", applyVideoFilters);

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      alert("Camera API is unavailable in this browser context. Please use HTTPS or localhost.");
      return false;
    }
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      videoEl.srcObject = mediaStream;
      await videoEl.play();
      applyVideoFilters();
      return true;
    } catch (err) {
      alert("Could not access camera: " + err.message);
      return false;
    }
  }

  function stopCamera() {
    if (mediaStream) {
      mediaStream.getTracks().forEach((track) => track.stop());
      mediaStream = null;
    }
    torchEnabled = false;
    if (torchBtn) torchBtn.textContent = "Flashlight OFF";
  }

  function drawOverlays(detections) {
    if (!overlayCanvas || !videoEl) return;
    overlayCanvas.width = videoEl.videoWidth || 640;
    overlayCanvas.height = videoEl.videoHeight || 480;
    const ctx = overlayCanvas.getContext("2d");
    ctx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);

    detections.forEach((det) => {
      if (!det.bbox || det.bbox.length !== 4) return;
      const [x, y, w, h] = det.bbox;
      ctx.strokeStyle = det.confidence >= 70 ? "#ef4444" : "#f59e0b";
      ctx.lineWidth = 3;
      ctx.strokeRect(x, y, w, h);
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      const label = `${det.label} (${det.confidence}%)`;
      ctx.fillRect(x, Math.max(0, y - 22), Math.min(280, label.length * 7 + 12), 20);
      ctx.fillStyle = "#ffffff";
      ctx.font = "12px sans-serif";
      ctx.fillText(label, x + 6, Math.max(14, y - 8));
    });
  }

  function renderDetections(detections) {
    if (!liveResultsList) return;
    if (!detections.length) {
      liveResultsList.innerHTML = "<li class='stat-label'>No suspicious camera indicators in current frame.</li>";
      return;
    }
    liveResultsList.innerHTML = detections
      .map(
        (d) =>
          `<li><strong>${d.label}</strong> (${d.confidence}% via ${d.method}) — ${d.details}</li>`
      )
      .join("");
  }

  async function inspectCurrentFrame() {
    if (!scanningActive || scanningPaused || !videoEl || !videoEl.videoWidth) return;
    const workCanvas = document.createElement("canvas");
    workCanvas.width = videoEl.videoWidth;
    workCanvas.height = videoEl.videoHeight;
    const ctx = workCanvas.getContext("2d");
    ctx.drawImage(videoEl, 0, 0, workCanvas.width, workCanvas.height);

    const mode = modeSelect ? modeSelect.value : "continuous";
    const connectivity = window.PrivacyGuardConnectivity
      ? window.PrivacyGuardConnectivity.getMode()
      : "offline";

    try {
      const frameData = workCanvas.toDataURL("image/jpeg", 0.78);
      const res = await fetch("/api/scan/frame", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          frame: frameData,
          inspection_mode: mode,
          lighting_condition: lightingSelect ? lightingSelect.value : "normal",
          brightness: brightnessInput ? parseFloat(brightnessInput.value) : 1.0,
          contrast: contrastInput ? parseFloat(contrastInput.value) : 1.0,
          use_ai: aiAssistCheckbox ? aiAssistCheckbox.checked : false,
          connectivity: connectivity,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        const dets = data.detections || [];
        drawOverlays(dets);
        renderDetections(dets);
        if (dets.length) {
          collectedDetections = collectedDetections.concat(dets).slice(-25);
        }
        return;
      }
    } catch (_err) {
      // Smoothly switch to local client-side offline analysis without crashing
      if (window.PrivacyGuardConnectivity) {
        window.PrivacyGuardConnectivity.checkNow();
      }
    }

    const fallbackDets = runLocalCanvasFallback(ctx, workCanvas.width, workCanvas.height, mode);
    drawOverlays(fallbackDets);
    renderDetections(fallbackDets);
    if (fallbackDets.length) {
      collectedDetections = collectedDetections.concat(fallbackDets).slice(-25);
    }
  }

  if (startBtn) {
    startBtn.addEventListener("click", async () => {
      const ok = await startCamera();
      if (!ok) return;
      scanningActive = true;
      scanningPaused = false;
      collectedDetections = [];
      if (finalStatusBox) finalStatusBox.style.display = "none";
      if (pauseBtn) {
        pauseBtn.disabled = false;
        pauseBtn.textContent = "Pause";
      }
      if (stopBtn) stopBtn.disabled = false;
      startBtn.disabled = true;

      if (scanIntervalId) clearInterval(scanIntervalId);
      scanIntervalId = setInterval(inspectCurrentFrame, 1500);
    });
  }

  if (pauseBtn) {
    pauseBtn.addEventListener("click", () => {
      scanningPaused = !scanningPaused;
      pauseBtn.textContent = scanningPaused ? "Resume" : "Pause";
    });
  }

  if (stopBtn) {
    stopBtn.addEventListener("click", async () => {
      scanningActive = false;
      if (scanIntervalId) clearInterval(scanIntervalId);
      stopCamera();
      if (startBtn) startBtn.disabled = false;
      if (pauseBtn) pauseBtn.disabled = true;
      stopBtn.disabled = true;

      const connectivity = window.PrivacyGuardConnectivity
        ? window.PrivacyGuardConnectivity.getMode()
        : "offline";
      const scanType = modeSelect ? modeSelect.value : "continuous";

      try {
        const res = await fetch("/api/scan/save-continuous", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            scan_type: scanType,
            scanning_mode: connectivity,
            location_label: locationInput ? locationInput.value : "",
            lighting_condition: lightingSelect ? lightingSelect.value : "normal",
            detections: collectedDetections,
          }),
        });
        if (res.ok) {
          const saved = await res.json();
          showFinalStatus(saved.final_safety_status, saved.scan_id);
          return;
        }
      } catch (_err) {
        // Offline summary
      }
      const statusMsg =
        collectedDetections.length > 0
          ? "WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected."
          : "Your inspected area appears SAFE.";
      showFinalStatus(statusMsg, null);
    });
  }

  function showFinalStatus(statusText, scanId) {
    if (!finalStatusBox) return;
    const isUnsafe = statusText.includes("WARNING");
    finalStatusBox.className = "safety-banner " + (isUnsafe ? "unsafe" : "safe");
    finalStatusBox.style.display = "block";
    finalStatusBox.innerHTML =
      `<div>${statusText}</div>` +
      (scanId
        ? `<div style="margin-top:8px;"><a class="btn btn-outline" href="/reports/generate/${scanId}">Download PDF Report</a> <a class="btn btn-secondary" href="/history/${scanId}">View Full Details</a></div>`
        : "");
  }

  // Flashlight / Torch control
  if (torchBtn) {
    torchBtn.addEventListener("click", async () => {
      if (!mediaStream) {
        alert("Start the camera scanner first to enable flashlight assistance.");
        return;
      }
      const track = mediaStream.getVideoTracks()[0];
      if (!track) return;
      const caps = track.getCapabilities ? track.getCapabilities() : {};
      if (!caps.torch) {
        alert("Torch/Flashlight hardware control is not supported by this browser/device camera. Use the native mobile app or external light for lens reflection.");
        return;
      }
      torchEnabled = !torchEnabled;
      try {
        await track.applyConstraints({ advanced: [{ torch: torchEnabled }] });
        torchBtn.textContent = torchEnabled ? "Flashlight ON" : "Flashlight OFF";
      } catch (err) {
        alert("Unable to toggle flashlight: " + err.message);
      }
    });
  }

  // Capture photo directly from live camera into the Image Inspection queue
  if (captureFrameBtn) {
    captureFrameBtn.addEventListener("click", async () => {
      if (!mediaStream || !videoEl.videoWidth) {
        const ok = await startCamera();
        if (!ok) return;
        setTimeout(() => captureFrameBtn.click(), 600);
        return;
      }
      const capCanvas = document.createElement("canvas");
      capCanvas.width = videoEl.videoWidth;
      capCanvas.height = videoEl.videoHeight;
      capCanvas.getContext("2d").drawImage(videoEl, 0, 0);
      capCanvas.toBlob((blob) => {
        if (!blob) return;
        const file = new File([blob], `capture_${Date.now()}.jpg`, { type: "image/jpeg" });
        offlineCapturedFiles.push(file);
        renderQueuedCaptures();
      }, "image/jpeg", 0.9);
    });
  }

  function renderQueuedCaptures() {
    const queueEl = document.getElementById("captured-queue-info");
    if (queueEl) {
      queueEl.textContent = `${offlineCapturedFiles.length} captured camera photo(s) queued for inspection.`;
    }
  }

  // Multi-image upload & inspection form
  const uploadForm = document.getElementById("image-inspection-form");
  if (uploadForm) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileInput = document.getElementById("multi-image-input");
      const resultsContainer = document.getElementById("image-inspection-results");
      const formData = new FormData();

      if (fileInput && fileInput.files.length) {
        for (const f of fileInput.files) {
          formData.append("images", f);
        }
      }
      offlineCapturedFiles.forEach((f) => formData.append("images", f));

      if (!formData.has("images")) {
        alert("Please select or capture at least one photograph.");
        return;
      }

      formData.append("location_label", locationInput ? locationInput.value : "");
      formData.append("inspection_mode", modeSelect ? modeSelect.value : "image_upload");
      formData.append("lighting_condition", lightingSelect ? lightingSelect.value : "normal");
      formData.append(
        "scanning_mode",
        window.PrivacyGuardConnectivity ? window.PrivacyGuardConnectivity.getMode() : "offline"
      );
      formData.append("brightness", brightnessInput ? brightnessInput.value : "1.0");
      formData.append("contrast", contrastInput ? contrastInput.value : "1.0");
      formData.append("use_ai", aiAssistCheckbox && aiAssistCheckbox.checked ? "true" : "false");

      resultsContainer.innerHTML = "<p>Inspecting photographs using OpenCV & AI analysis...</p>";
      try {
        const res = await fetch("/api/scan/images", { method: "POST", body: formData });
        const data = await res.json();
        if (!res.ok) {
          resultsContainer.innerHTML = `<div class="alert alert-danger">${data.error || "Inspection failed."}</div>`;
          return;
        }
        offlineCapturedFiles = [];
        renderQueuedCaptures();

        const isUnsafe = data.final_safety_status.includes("WARNING");
        let html = `<div class="safety-banner ${isUnsafe ? "unsafe" : "safe"}">${data.final_safety_status}</div>`;
        html += `<p style="margin-top:10px;"><a class="btn btn-primary" href="/reports/generate/${data.scan_id}">Download PDF Report</a> <a class="btn btn-outline" href="/history/${data.scan_id}">Open Scan Report</a></p>`;
        html += `<div class="grid-2" style="margin-top:16px;">`;
        data.results.forEach((item) => {
          const detRows = item.detections.length
            ? item.detections
                .map(
                  (d) =>
                    `<li><strong>${d.label}</strong> (${d.confidence}% · ${d.method}): ${d.details}</li>`
                )
                .join("")
            : "<li>No suspicious camera indicators found in this photograph.</li>";

          html += `
            <div class="card">
              <h3>${item.original_filename}</h3>
              <p><strong>Status:</strong> ${item.status} · <strong>Max Confidence:</strong> ${item.max_confidence}%</p>
              <img src="${item.annotated_url}" alt="Inspected result" style="width:100%; border-radius:8px; border:1px solid #cbd5e1; margin-bottom:10px;" />
              <p>${item.summary}</p>
              ${item.ai_notes ? `<p class="alert alert-info">${item.ai_notes}</p>` : ""}
              <ul>${detRows}</ul>
            </div>`;
        });
        html += `</div>`;
        resultsContainer.innerHTML = html;
      } catch (err) {
        resultsContainer.innerHTML = `<div class="alert alert-danger">Inspection error: ${err.message}</div>`;
      }
    });
  }
})();
