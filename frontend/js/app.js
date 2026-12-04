/**
 * Main AirLink Dashboard Application Controller.
 */

import * as api from "./api.js";
import { createWebSocketClient } from "./ws.js";
import { escapeHtml, setStatus, closeModal } from "./utils.js";
import { renderConnectionCard } from "./components/connectionCard.js";
import { renderApTable } from "./components/apTable.js";
import { renderBestMetrics } from "./components/bestMetrics.js";
import {
    updateTerminalHeader,
    appendTerminalLine,
    hydrateInitialLogs,
    loadInitialTerminalLogs,
    togglePingStream,
    clearTerminalLogs,
    copyTerminalLogs,
} from "./components/terminalMonitor.js";

let currentState = null;
let pendingAutoBssid = null;

function renderDashboard(state) {
    currentState = state;
    const link = state.current_connection || {};

    if (state.last_updated) {
        const date = new Date(state.last_updated);
        document.getElementById("lastUpdated").textContent = `Updated: ${date.toLocaleTimeString()}`;
    }

    setStatus(
        state.status_message || "Ready",
        state.is_scanning || state.is_testing || state.is_switching
    );

    updateTerminalHeader(link);
    renderConnectionCard(state);
    renderApTable(state);
    renderBestMetrics(state);
}

async function fetchDashboardState() {
    try {
        const { res, data } = await api.fetchDashboard();
        if (res.ok) {
            renderDashboard(data);
        }
    } catch (err) {
        console.error("Dashboard fetch error:", err);
    }
}

async function triggerScan() {
    setStatus("Scanning wireless channels...", true);
    try {
        const { data } = await api.scanWifi();
        setStatus(data.explanation || data.status_message || data.message || "Scan completed.");
        fetchDashboardState();
    } catch (err) {
        setStatus(`Scan error: ${err.message}`);
    }
}

async function onSelectSSIDChange(val) {
    if (!val) return;
    setStatus(`Switching active target network to '${val}'...`, true);
    try {
        const { data } = await api.selectSsid(val);
        setStatus(data.status_message || data.message || `Target network switched to '${val}'.`);
        fetchDashboardState();
    } catch (err) {
        setStatus(`Error selecting SSID: ${err.message}`);
    }
}

async function testCurrentConnection() {
    setStatus("Testing active connection performance...", true);
    try {
        const { res, data } = await api.testCurrent(true);
        if (res.ok && data.success) {
            setStatus(data.message);
        } else {
            const msg = data.detail || data.message || "Test could not be completed";
            setStatus(`Notice: ${msg}`);
        }
        fetchDashboardState();
    } catch (err) {
        setStatus(`Performance test failed: ${err.message}`);
    }
}

async function connectBSSID(bssid) {
    if (!currentState) return;
    const ssid = currentState.selected_ssid;
    setStatus(`Pinning and switching to BSSID ${bssid}...`, true);
    try {
        const { res, data } = await api.connectBssid(bssid, ssid);
        if (res.ok && data.success) {
            setStatus(`Switch successful: ${data.message}`);
        } else {
            const errMsg =
                data.message ||
                data.detail ||
                (res.status === 409
                    ? "A network test or switch is in progress."
                    : `Switch failed (HTTP ${res.status})`);
            alert(`Switch notice: ${errMsg}`);
            setStatus(`Switch notice: ${errMsg}`);
        }
        fetchDashboardState();
    } catch (err) {
        alert(`Error connecting to BSSID: ${err.message}`);
        setStatus(`Connection error: ${err.message}`);
    }
}

async function testAP(bssid) {
    if (!currentState) return;
    const ssid = currentState.selected_ssid;
    setStatus(`Testing AP ${bssid}...`, true);
    try {
        const { res, data } = await api.testAp(bssid, ssid, true);
        if (res.ok && data.success) {
            setStatus(data.message);
        } else {
            const msg = data.detail || data.message || "Test incomplete";
            setStatus(`Test notice: ${msg}`);
        }
        fetchDashboardState();
    } catch (err) {
        setStatus(`Test failed: ${err.message}`);
    }
}

function openTestAllModal() {
    document.getElementById("testAllModal").classList.add("open");
}

async function proceedTestAll() {
    closeModal("testAllModal");
    setStatus("Starting sequential performance test of all candidate APs...", true);
    try {
        const { res, data } = await api.testAll();
        if (res.ok && data.success) {
            setStatus(data.message);
        } else {
            const msg = data.detail || data.message || "Testing finished";
            setStatus(msg);
        }
        fetchDashboardState();
    } catch (err) {
        setStatus(`Test failed: ${err.message}`);
    }
}

async function openAutoSelectModal() {
    setStatus("Evaluating candidate access points...", true);
    try {
        const { res, data } = await api.fetchAutoSelect();
        setStatus("Evaluation complete.");

        if (!res.ok) {
            alert(`Auto-select notice: ${data.detail || "Evaluation failed"}`);
            return;
        }

        if (!data.candidate) {
            alert(data.reason || "No eligible candidate access point found.");
            return;
        }

        pendingAutoBssid = data.candidate.bssid;

        const c = data.candidate;
        const scoreText = c.quality_score
            ? `Quality Score: ${c.quality_score}/100`
            : "Preliminary (Signal Strength)";
        const dlText = c.download_speed_mbps ? `${c.download_speed_mbps} Mbps` : "Not measured";
        const latText = c.latency_ms ? `${c.latency_ms} ms` : "Not measured";

        document.getElementById("autoModalBody").innerHTML = `
            <p style="margin-bottom: 14px;"><strong>${escapeHtml(data.reason)}</strong></p>
            <div style="background: rgba(240, 247, 255, 0.7); padding: 18px; border-radius: 14px; border: 1.5px solid var(--blue-pastel); box-shadow: var(--shadow-card);">
                <div style="display:flex; justify-content:space-between; margin-bottom:8px;">
                    <span style="font-weight:700;">Target BSSID:</span> <span class="bssid-code">${c.bssid}</span>
                </div>
                <div style="margin-top: 6px;"><strong>Band & Channel:</strong> ${c.band}, Channel ${c.channel} (${c.frequency_mhz} MHz)</div>
                <div style="margin-top: 6px;"><strong>Signal Strength:</strong> ${c.signal_dbm} dBm (${c.signal_pct}%)</div>
                <div style="margin-top: 6px;"><strong>Download Throughput:</strong> ${dlText}</div>
                <div style="margin-top: 6px;"><strong>Gateway Latency:</strong> ${latText}</div>
                <div style="margin-top: 10px;"><strong>Assessment:</strong> <span class="badge badge-purple">${scoreText}</span></div>
            </div>
            <p style="margin-top: 14px; color: var(--text-muted); font-size: 0.82rem;">
                Clicking 'Connect & Switch' will lock NetworkManager to this specific BSSID and verify physical link establishment.
            </p>
        `;
        document.getElementById("autoSelectModal").classList.add("open");
    } catch (err) {
        alert(`Auto-select evaluation failed: ${err.message}`);
    }
}

async function confirmAutoSwitch() {
    closeModal("autoSelectModal");
    if (pendingAutoBssid) {
        await connectBSSID(pendingAutoBssid);
    }
}

async function returnToAutomaticSelection() {
    setStatus("Unlocking BSSID lock and restoring automatic AP roaming...", true);
    try {
        const { res, data } = await api.returnAutomatic();
        if (res.ok && data.success) {
            setStatus(data.message);
        } else {
            const msg = data.detail || data.message || "Failed to restore automatic roaming";
            alert(`Auto roam notice: ${msg}`);
            setStatus(`Auto roam notice: ${msg}`);
        }
        fetchDashboardState();
    } catch (err) {
        alert(`Error: ${err.message}`);
    }
}

// Expose handlers for inline HTML event attributes
Object.assign(window, {
    triggerScan,
    onSelectSSIDChange,
    testCurrentConnection,
    connectBSSID,
    testAP,
    openTestAllModal,
    proceedTestAll,
    openAutoSelectModal,
    confirmAutoSwitch,
    returnToAutomaticSelection,
    closeModal,
    togglePingStream,
    clearTerminalLogs,
    copyTerminalLogs,
});

const wsClient = createWebSocketClient({
    onInit: (data) => {
        if (data.state) renderDashboard(data.state);
        if (data.logs) hydrateInitialLogs(data.logs);
    },
    onTerminalLog: (log) => appendTerminalLine(log),
    onStateUpdate: (state) => renderDashboard(state),
});

window.addEventListener("DOMContentLoaded", () => {
    wsClient.connect();
    fetchDashboardState();
    setInterval(fetchDashboardState, 4000);
    loadInitialTerminalLogs();
});

