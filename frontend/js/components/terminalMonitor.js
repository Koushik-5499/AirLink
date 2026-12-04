/**
 * Live Ping & Channel Monitor terminal UI component.
 */

import * as api from "../api.js";

let terminalLogsLoaded = false;
let pingStreamPaused = false;

export function updateTerminalHeader(link) {
    const chElem = document.getElementById("termActiveChannel");
    if (chElem) {
        chElem.textContent = link.channel ? `Ch ${link.channel} (${link.band || "Wi-Fi"})` : "Disconnected";
    }
    const bssidElem = document.getElementById("termActiveBSSID");
    if (bssidElem) {
        bssidElem.textContent = link.bssid || "--:--:--:--:--:--";
    }
    const targetElem = document.getElementById("termActiveTarget");
    if (targetElem) {
        targetElem.textContent = link.gateway_ip ? `Gateway (${link.gateway_ip})` : "DNS (1.1.1.1)";
    }
    const termTitle = document.getElementById("terminalWindowTitle");
    if (termTitle) {
        termTitle.textContent = `airlink@ping-monitor: ~ / live-icmp-stream (${link.interface || "wlp0s20f3"})`;
    }
}

export function appendTerminalLine(entry) {
    if (!entry || !entry.text) return;
    const screen = document.getElementById("terminalScreen");
    if (!screen) return;

    const timeStr = entry.timestamp
        ? new Date(entry.timestamp).toLocaleTimeString()
        : new Date().toLocaleTimeString();

    const level = (entry.level || "info").toLowerCase();
    let source = (entry.source || "ping").toLowerCase();
    if (level === "ping_out") source = "OUT";
    else if (level === "ping_in") source = "IN";
    else if (level === "ping_timeout") source = "LOST";
    else if (level === "channel") source = "CHANNEL";

    const lineDiv = document.createElement("div");
    lineDiv.className = `term-line ${level}`;

    const timeSpan = document.createElement("span");
    timeSpan.className = "term-time";
    timeSpan.textContent = `[${timeStr}]`;

    const tagSpan = document.createElement("span");
    tagSpan.className = `term-tag ${level}`;
    tagSpan.textContent = source;

    const textSpan = document.createElement("span");
    textSpan.className = `term-text ${level}`;
    textSpan.textContent = entry.text;

    lineDiv.appendChild(timeSpan);
    lineDiv.appendChild(tagSpan);
    lineDiv.appendChild(textSpan);
    screen.appendChild(lineDiv);

    while (screen.childElementCount > 400) {
        screen.removeChild(screen.firstChild);
    }

    const autoScroll = document.getElementById("terminalAutoScroll");
    if (autoScroll && autoScroll.checked) {
        screen.scrollTop = screen.scrollHeight;
    }
}

export function hydrateInitialLogs(logs) {
    const screen = document.getElementById("terminalScreen");
    if (screen && screen.childElementCount === 0 && Array.isArray(logs)) {
        logs.forEach((l) => appendTerminalLine(l));
        terminalLogsLoaded = true;
    }
}

export async function loadInitialTerminalLogs() {
    if (terminalLogsLoaded) return;
    try {
        const { res, data } = await api.fetchTerminalLogs(40);
        if (res.ok && Array.isArray(data) && data.length > 0) {
            const screen = document.getElementById("terminalScreen");
            screen.innerHTML = "";
            data.forEach((l) => appendTerminalLine(l));
            terminalLogsLoaded = true;
        }
    } catch (err) {
        console.error("Failed to load initial ping logs:", err);
    }
}

export async function togglePingStream() {
    try {
        pingStreamPaused = !pingStreamPaused;
        await api.togglePing(!pingStreamPaused);
        const btnText = document.getElementById("btnTogglePingText");
        if (btnText) {
            btnText.textContent = pingStreamPaused ? "▶ Resume" : "⏸ Pause";
        }
        const badge = document.getElementById("terminalLiveBadge");
        if (badge) {
            badge.className = pingStreamPaused ? "badge badge-yellow" : "badge badge-green";
            badge.innerHTML = pingStreamPaused
                ? "PAUSED"
                : '<span class="live-dot" style="width:6px;height:6px;"></span> LIVE ICMP STREAM';
        }
    } catch (err) {
        console.error("Toggle ping error:", err);
    }
}

export function clearTerminalLogs() {
    const screen = document.getElementById("terminalScreen");
    if (screen) {
        screen.innerHTML = "";
        appendTerminalLine({
            text: "Ping buffer cleared. Listening for incoming packets...",
            level: "system",
            source: "monitor",
            timestamp: new Date().toISOString(),
        });
    }
}

export function copyTerminalLogs() {
    const screen = document.getElementById("terminalScreen");
    if (!screen) return;
    const text = screen.innerText || screen.textContent || "";
    navigator.clipboard
        .writeText(text)
        .then(() => {
            const btn = document.getElementById("btnCopyTerminal");
            if (btn) {
                const original = btn.innerHTML;
                btn.innerHTML = "<span>Copied!</span>";
                setTimeout(() => {
                    btn.innerHTML = original;
                }, 2000);
            }
        })
        .catch((err) => {
            alert("Failed to copy logs: " + err);
        });
}

