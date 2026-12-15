/**
 * frontend/static/js/online_scan.js
 * Triggers real local network inspection via /api/scan/network
 * and renders device name, IP, MAC, manufacturer, type, status, and suspicion explanation.
 */

(function () {
  const scanBtn = document.getElementById("btn-run-network-scan");
  const locInput = document.getElementById("network-location-input");
  const outDiv = document.getElementById("network-scan-output");

  if (!scanBtn || !outDiv) return;

  scanBtn.addEventListener("click", async () => {
    if (
      window.PrivacyGuardConnectivity &&
      window.PrivacyGuardConnectivity.getMode() === "offline"
    ) {
      outDiv.innerHTML =
        "<div class='alert alert-warning'>You are currently in Offline Mode. Connect to Wi-Fi/internet to inspect network devices, or use Offline Scanning Mode.</div>";
      return;
    }

    scanBtn.disabled = true;
    scanBtn.textContent = "Scanning Local Network...";
    outDiv.innerHTML = "<p>Probing ARP table, local subnet hosts, MAC OUI vendors, and camera streaming ports...</p>";

    try {
      const res = await fetch("/api/scan/network", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ location_label: locInput ? locInput.value : "" }),
      });
      const data = await res.json();
      if (!res.ok) {
        outDiv.innerHTML = `<div class="alert alert-danger">${data.error || "Network scan failed."}</div>`;
        return;
      }

      const isUnsafe = data.final_safety_status.includes("WARNING");
      let html = `
        <div class="card">
          <p><strong>Local IP:</strong> ${data.network_info.local_ip} · <strong>Subnet:</strong> ${data.network_info.subnet}</p>
          <p>${data.summary}</p>
          <div class="safety-banner ${isUnsafe ? "unsafe" : "safe"}">${data.final_safety_status}</div>
          <p style="margin-top:12px;">
            <a class="btn btn-primary" href="/reports/generate/${data.scan_id}">Download PDF Report</a>
          </p>
        </div>
        <div class="card table-wrap">
          <table>
            <thead>
              <tr>
                <th>Device Name</th>
                <th>IP Address</th>
                <th>MAC Address</th>
                <th>Manufacturer</th>
                <th>Device Type</th>
                <th>Status</th>
                <th>Suspicious Status & Explanation</th>
              </tr>
            </thead>
            <tbody>
      `;

      data.devices.forEach((d) => {
        html += `
          <tr>
            <td>${d.device_name}</td>
            <td><code>${d.ip_address}</code></td>
            <td><code>${d.mac_address}</code></td>
            <td>${d.manufacturer}</td>
            <td>${d.device_type}</td>
            <td>${d.network_status}</td>
            <td>
              <strong style="color:${d.is_suspicious ? "#b91c1c" : "#15803d"}">
                ${d.is_suspicious ? "SUSPICIOUS" : "Safe"}
              </strong><br/>
              <small>${d.suspicion_reason}</small>
            </td>
          </tr>`;
      });

      html += `</tbody></table></div>`;
      outDiv.innerHTML = html;
    } catch (err) {
      outDiv.innerHTML = `<div class="alert alert-danger">Error: ${err.message}</div>`;
    } finally {
      scanBtn.disabled = false;
      scanBtn.textContent = "Scan Network Now";
    }
  });
})();
