/**
 * WebSocket client with automatic reconnection for live state & terminal updates.
 */

export function createWebSocketClient({ onInit, onTerminalLog, onStateUpdate }) {
    let ws = null;

    function connect() {
        const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsUrl = `${protocol}//${window.location.host}/ws`;

        try {
            ws = new WebSocket(wsUrl);
            ws.onopen = () => {
                console.log("WebSocket connected");
            };
            ws.onmessage = (event) => {
                if (event.data === "pong") return;
                try {
                    const data = JSON.parse(event.data);
                    if (data.type === "init") {
                        onInit?.(data);
                    } else if (data.type === "terminal_log") {
                        onTerminalLog?.(data.log);
                    } else {
                        onStateUpdate?.(data);
                    }
                } catch (err) {
                    console.error("WS parse error:", err);
                }
            };
            ws.onclose = () => {
                setTimeout(connect, 2000);
            };
            ws.onerror = (err) => {
                console.error("WS error:", err);
                ws.close();
            };
        } catch (err) {
            console.error("WS init exception:", err);
            setTimeout(connect, 3000);
        }
    }

    return { connect };
}

