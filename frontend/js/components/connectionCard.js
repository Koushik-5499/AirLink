/**
 * Current Wi-Fi connection status & channel survey UI component.
 */

export function renderConnectionCard(state) {
    const link = state.current_connection || {};

    document.getElementById("activeIfaceBadge").textContent = `Interface: ${link.interface || "auto"}`;

    document.getElementById("curSSID").textContent = link.ssid || "--";
    document.getElementById("curConnName").textContent = link.connection_name
        ? `Profile: ${link.connection_name}`
        : "--";
    document.getElementById("curBSSID").textContent = link.bssid || "--:--:--:--:--:--";
    document.getElementById("curFreq").textContent = link.frequency_mhz
        ? `${link.frequency_mhz} MHz`
        : "-- MHz";

    document.getElementById("curChannel").textContent = link.channel ? `Ch ${link.channel}` : "--";
    document.getElementById("curBand").textContent = link.band || "--";

    if (link.signal_dbm !== null && link.signal_dbm !== undefined) {
        document.getElementById("curSignal").textContent = `${link.signal_dbm} dBm`;
        document.getElementById("curSignalPct").textContent = `${link.signal_pct}% Signal`;
    } else {
        document.getElementById("curSignal").textContent = "-- dBm";
        document.getElementById("curSignalPct").textContent = "--%";
    }

    const statusText = document.getElementById("curStatusText");
    if (link.connected) {
        statusText.innerHTML =
            '<span class="badge badge-green"><span class="live-dot" style="width:6px;height:6px;"></span> Connected</span>';
        document.getElementById("connStateBadge").textContent = "CONNECTED";
    } else {
        statusText.innerHTML = '<span class="badge badge-red">Disconnected</span>';
        document.getElementById("connStateBadge").textContent = "DISCONNECTED";
    }
    document.getElementById("curIP").textContent = link.ip_address ? `IP: ${link.ip_address}` : "IP: --";

    const surveyElem = document.getElementById("channelSurveyNote");
    surveyElem.textContent =
        link.channel_utilization_text || "Channel utilization unavailable on this Wi-Fi adapter/driver.";
}

