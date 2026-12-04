/**
 * REST API client for AirLink backend endpoints.
 */

async function requestJson(url, options = {}) {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => ({}));
    return { res, data };
}

export function fetchDashboard() {
    return requestJson("/api/dashboard");
}

export function scanWifi() {
    return requestJson("/api/scan", { method: "POST" });
}

export function selectSsid(ssid) {
    return requestJson("/api/select-ssid", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ssid }),
    });
}

export function connectBssid(bssid, ssid) {
    return requestJson("/api/connect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bssid, ssid }),
    });
}

export function returnAutomatic() {
    return requestJson("/api/return-automatic", { method: "POST" });
}

export function fetchAutoSelect() {
    return requestJson("/api/auto-select");
}

export function testCurrent(runSpeedtest = true) {
    return requestJson("/api/test/current", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ run_speedtest: runSpeedtest }),
    });
}

export function testAp(bssid, ssid, runSpeedtest = true) {
    return requestJson("/api/test/ap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bssid, ssid, run_speedtest: runSpeedtest }),
    });
}

export function testAll() {
    return requestJson("/api/test/all", { method: "POST" });
}

export function fetchTerminalLogs(limit = 40) {
    return requestJson(`/api/terminal/logs?limit=${encodeURIComponent(limit)}`);
}

export function togglePing(enabled) {
    return requestJson("/api/terminal/toggle-ping", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled }),
    });
}

