/**
 * SSID selector & Candidate Access Points table UI component.
 */

import { escapeHtml } from "../utils.js";

export function renderApTable(state) {
    const link = state.current_connection || {};
    const select = document.getElementById("ssidSelect");
    const currentSel = state.selected_ssid || "";

    let selectHtml = '<option value="">Select SSID...</option>';
    if (state.available_ssids) {
        state.available_ssids.forEach((s) => {
            const selected = s === currentSel ? "selected" : "";
            selectHtml += `<option value="${escapeHtml(s)}" ${selected}>${escapeHtml(s)}</option>`;
        });
    }
    select.innerHTML = selectHtml;

    const count = state.same_ssid_count || 0;
    const badge = document.getElementById("candidateCountBadge");
    badge.textContent = `${count} Candidate${count === 1 ? "" : "s"}`;
    badge.className = state.can_switch ? "badge badge-green" : "badge badge-yellow";

    document.getElementById("sameSsidExplanation").textContent = state.status_message || "";

    const tbody = document.getElementById("apTableBody");
    const candidates = state.candidate_aps || [];

    if (candidates.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9" style="text-align: center; padding: 32px; color: var(--text-muted);">
                    No candidates discovered for SSID '${escapeHtml(currentSel || "Selected Network")}'.
                </td>
            </tr>
        `;
        return;
    }

    let rowsHtml = "";
    candidates.forEach((ap) => {
        const isActive =
            link.connected && link.bssid && ap.bssid.toUpperCase() === link.bssid.toUpperCase();
        const rowClass = isActive ? "active-row" : "";
        const activeBadge = isActive
            ? '<span class="badge badge-green" style="margin-left: 6px;"><span class="live-dot" style="width:5px;height:5px;"></span> Active</span>'
            : "";

        const bandBadgeClass =
            ap.band === "5 GHz" ? "badge-blue" : ap.band === "6 GHz" ? "badge-purple" : "badge-pink";

        let clientDisplay = `<span style="color: var(--text-muted); font-size: 0.76rem;">${escapeHtml(
            ap.client_count_note
        )}</span>`;
        if (ap.connected_clients !== null && ap.connected_clients !== undefined) {
            clientDisplay = `<span class="badge badge-blue">${ap.connected_clients} devices</span>`;
        }

        const dlDisplay = ap.download_speed_mbps
            ? `<strong style="color: #0284C7;">${ap.download_speed_mbps}</strong> Mbps`
            : '<span style="color: var(--text-muted);">--</span>';
        const ulDisplay = ap.upload_speed_mbps
            ? `<strong style="color: #DB2777;">${ap.upload_speed_mbps}</strong> Mbps`
            : '<span style="color: var(--text-muted);">--</span>';
        const latDisplay = ap.latency_ms
            ? `<strong style="color: #7C3AED;">${ap.latency_ms}</strong> ms`
            : '<span style="color: var(--text-muted);">--</span>';

        const isSwitchDisabled =
            isActive || !state.can_switch || state.is_switching || state.is_testing;
        const isTestDisabled = state.is_testing || state.is_switching;

        rowsHtml += `
            <tr class="${rowClass}">
                <td><strong style="color: #0369A1;">Ch ${ap.channel}</strong></td>
                <td><span class="badge ${bandBadgeClass}">${escapeHtml(ap.band)}</span></td>
                <td><span class="bssid-code">${ap.bssid}</span>${activeBadge}</td>
                <td>
                    <div><strong style="color: var(--text-heading);">${ap.signal_dbm} dBm</strong> <span style="font-size:0.75rem; color:var(--text-muted);">(${ap.signal_pct}%)</span></div>
                </td>
                <td>${clientDisplay}</td>
                <td>${dlDisplay}</td>
                <td>${ulDisplay}</td>
                <td>${latDisplay}</td>
                <td>
                    <div style="display: flex; gap: 8px;">
                        ${
                            isActive
                                ? '<button class="btn btn-sm btn-green" disabled>Connected</button>'
                                : `<button class="btn btn-sm btn-primary" onclick="connectBSSID('${ap.bssid}')" ${
                                      isSwitchDisabled ? "disabled" : ""
                                  }>Connect</button>`
                        }
                        <button class="btn btn-sm btn-pink" onclick="testAP('${ap.bssid}')" ${
                            isTestDisabled ? "disabled" : ""
                        }>Test</button>
                    </div>
                </td>
            </tr>
        `;
    });
    tbody.innerHTML = rowsHtml;
}

