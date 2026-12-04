/**
 * Best Network metrics summary cards UI component.
 */

export function renderBestMetrics(state) {
    const best = state.best_metrics || {};

    if (best.best_download && best.best_download.download_speed_mbps) {
        document.getElementById("bestDownloadMetric").textContent = `${best.best_download.download_speed_mbps} Mbps`;
        document.getElementById(
            "bestDownloadDesc"
        ).textContent = `AP ${best.best_download.bssid} (Ch ${best.best_download.channel}, ${best.best_download.band})`;
    } else {
        document.getElementById("bestDownloadMetric").textContent = "-- Mbps";
        document.getElementById("bestDownloadDesc").textContent = "Run tests to identify fastest AP";
    }

    if (best.best_upload && best.best_upload.upload_speed_mbps) {
        document.getElementById("bestUploadMetric").textContent = `${best.best_upload.upload_speed_mbps} Mbps`;
        document.getElementById(
            "bestUploadDesc"
        ).textContent = `AP ${best.best_upload.bssid} (Ch ${best.best_upload.channel}, ${best.best_upload.band})`;
    } else {
        document.getElementById("bestUploadMetric").textContent = "-- Mbps";
        document.getElementById("bestUploadDesc").textContent = "Run tests to identify fastest AP";
    }

    if (best.lowest_latency && best.lowest_latency.latency_ms) {
        document.getElementById("bestLatencyMetric").textContent = `${best.lowest_latency.latency_ms} ms`;
        document.getElementById(
            "bestLatencyDesc"
        ).textContent = `AP ${best.lowest_latency.bssid} (Ch ${best.lowest_latency.channel}, ${best.lowest_latency.band})`;
    } else {
        document.getElementById("bestLatencyMetric").textContent = "-- ms";
        document.getElementById("bestLatencyDesc").textContent = "Run tests to identify lowest ping";
    }

    if (best.best_overall && best.best_overall.quality_score) {
        document.getElementById("bestOverallMetric").textContent = `${best.best_overall.quality_score} / 100`;
        document.getElementById(
            "bestOverallDesc"
        ).textContent = `AP ${best.best_overall.bssid} (${best.best_overall.band}, Ch ${best.best_overall.channel})`;
    } else {
        document.getElementById("bestOverallMetric").textContent = "-- / 100";
        document.getElementById("bestOverallDesc").textContent = "Composite Quality Score";
    }
}

