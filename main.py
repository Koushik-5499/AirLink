#!/usr/bin/env python3
"""
AirLink – Smart Wi-Fi Optimizer
Location: /data/AirLink/main.py
Tagline: Find the best connection. Switch instantly.
Starts the local dashboard server or provides direct terminal CLI control.
Strictly live system measurements. No database.
"""

import argparse
import sys
import uvicorn
from backend.config import SERVER_HOST, SERVER_PORT
from backend.wifi.scanner import get_wifi_interface, get_current_link_status, scan_wifi, group_same_ssid_candidates
from backend.wifi.connection_manager import ConnectionManager
from backend.services.performance import get_default_gateway, ping_target, measure_download_speed, measure_upload_speed
from backend.services.optimizer import recommend_best_candidate

def cmd_serve(args):
    """Starts the localhost web dashboard."""
    host = args.host or SERVER_HOST
    port = args.port or SERVER_PORT
    print("=" * 70)
    print(" AirLink – Smart Wi-Fi Optimizer")
    print(" Tagline       : Find the best connection. Switch instantly.")
    print(f" Dashboard URL : http://{host}:{port}")
    print(f" Binding       : {host} (Strict Localhost)")
    print(f" Data Mode     : Live System Measurements Only (No Database)")
    print("=" * 70)
    uvicorn.run("backend.api:app", host=host, port=port, log_level="info")

def cmd_status(args):
    """Displays current active Wi-Fi link parameters."""
    iface = get_wifi_interface()
    link = get_current_link_status(iface)

    print("\n--- Current Wi-Fi Connection Status ---")
    print(f"Interface         : {iface}")
    print(f"State             : {'CONNECTED' if link.connected else 'DISCONNECTED'}")
    print(f"SSID              : {link.ssid or '--'}")
    print(f"Active BSSID      : {link.bssid or '--'}")
    print(f"Band / Channel    : {link.band or '--'} / Channel {link.channel or '--'} ({link.frequency_mhz or '--'} MHz)")
    print(f"Signal Strength   : {link.signal_dbm or '--'} dBm ({link.signal_pct or '--'}%)")
    print(f"PHY Bitrates      : RX {link.rx_bitrate or '--'} | TX {link.tx_bitrate or '--'}")
    print(f"IP / Gateway      : {link.ip_address or '--'} / {link.gateway_ip or '--'}")
    print(f"Connection Profile: {link.connection_name or '--'}")
    print(f"Channel Survey    : {link.channel_utilization_text}")
    print("---------------------------------------\n")

def cmd_scan(args):
    """Scans live spectrum and groups same-SSID candidate access points."""
    target_ssid = args.ssid
    iface = get_wifi_interface()
    print(f"[*] Scanning Wi-Fi channels on interface {iface}...")
    aps = scan_wifi(rescan=not args.no_rescan, iface=iface)
    
    sel_ssid, candidates, can_switch, explanation = group_same_ssid_candidates(aps, target_ssid)
    print(f"\nDiscovered {len(aps)} total access points in range.")
    print(f"Selected Network: '{sel_ssid}'")
    print(f"Candidate APs   : {len(candidates)} distinct BSSID(s)")
    print(f"Switching Status: {'ENABLED' if can_switch else 'DISABLED'}")
    print(f"Notes           : {explanation}\n")

    if candidates:
        print(f"{'BSSID':<20} {'BAND':<10} {'CHANNEL':<10} {'SIGNAL':<12} {'RATE':<14} {'ACTIVE'}")
        print("-" * 75)
        for c in candidates:
            active_marker = "*" if c.in_use else ""
            print(f"{c.bssid:<20} {c.band:<10} Ch {c.channel:<7} {c.signal_dbm} dBm ({c.signal_pct}%) {c.rate or '--':<14} {active_marker}")
        print("-" * 75)
    print()

def cmd_switch(args):
    """Executes real switching to candidate BSSID with physical verification."""
    bssid = args.bssid
    target_ssid = args.ssid
    iface = get_wifi_interface()

    print(f"[*] Validating and scanning for candidate BSSID {bssid}...")
    aps = scan_wifi(rescan=False, iface=iface)
    sel_ssid, candidates, can_switch, _ = group_same_ssid_candidates(aps, target_ssid)

    cm = ConnectionManager.get_instance()
    print(f"[*] Initiating verified switch to BSSID {bssid} on network '{sel_ssid}'...")
    res = cm.switch_to_bssid(bssid, sel_ssid, candidates)

    if res.success:
        print(f"[✓] SUCCESS: {res.message}")
    else:
        print(f"[✗] SWITCH FAILED: {res.message}")
        sys.exit(1)

def cmd_roam(args):
    """Restores automatic AP selection by clearing BSSID lock."""
    cm = ConnectionManager.get_instance()
    print("[*] Unlocking BSSID restriction on NetworkManager profile...")
    res = cm.return_to_automatic_selection(args.ssid)
    if res.success:
        print(f"[✓] {res.message}")
    else:
        print(f"[✗] FAILED: {res.message}")
        sys.exit(1)

def cmd_test(args):
    """Measures live performance on active connection."""
    iface = get_wifi_interface()
    link = get_current_link_status(iface)
    if not link.connected:
        print("[✗] Error: Wi-Fi interface is disconnected.")
        sys.exit(1)

    print(f"[*] Measuring live performance on active AP: {link.bssid} ({link.ssid})...")
    gw = get_default_gateway(iface)
    if gw:
        print(f"[*] Pinging default gateway ({gw})...")
        gw_res = ping_target(gw, count=5)
        if gw_res["success"]:
            print(f"    Gateway Latency : avg={gw_res['avg_ms']} ms, jitter={gw_res['jitter_ms']} ms, loss={gw_res['packet_loss_pct']}%")

    print("[*] Testing external internet latency (1.1.1.1)...")
    net_res = ping_target("1.1.1.1", count=4)
    if net_res["success"]:
        print(f"    Internet Latency: avg={net_res['avg_ms']} ms, jitter={net_res['jitter_ms']} ms, loss={net_res['packet_loss_pct']}%")

    print("[*] Testing live download throughput...")
    dl_mbps, dl_err = measure_download_speed(bytes_to_fetch=10_000_000)
    if dl_mbps:
        print(f"    Download Speed  : {dl_mbps} Mbps")
    else:
        print(f"    Download Speed  : Failed ({dl_err})")

    print("[*] Testing live upload throughput...")
    ul_mbps, ul_err = measure_upload_speed(payload_bytes=2_000_000)
    if ul_mbps:
        print(f"    Upload Speed    : {ul_mbps} Mbps")
    else:
        print(f"    Upload Speed    : Failed ({ul_err})")

def cmd_auto_select(args):
    """Evaluates candidates and recommends the best AP, requiring user confirmation."""
    iface = get_wifi_interface()
    aps = scan_wifi(rescan=True, iface=iface)
    sel_ssid, candidates, can_switch, _ = group_same_ssid_candidates(aps, args.ssid)
    current_bssid = get_current_link_status(iface).bssid

    rec = recommend_best_candidate(candidates, current_bssid)
    print("\n--- Auto-Select Recommendation ---")
    print(f"Reason: {rec.reason}")
    if rec.candidate:
        c = rec.candidate
        print(f"Candidate: {c.bssid} ({c.band}, Channel {c.channel}, Signal: {c.signal_dbm} dBm)")
        print(f"Requires Confirmation: {rec.requires_confirmation}")
        confirm = input("\nDo you wish to switch to this access point now? [y/N]: ").strip().lower()
        if confirm == "y":
            cm = ConnectionManager.get_instance()
            res = cm.switch_to_bssid(c.bssid, sel_ssid, candidates)
            if res.success:
                print(f"[✓] {res.message}")
            else:
                print(f"[✗] Switch failed: {res.message}")
        else:
            print("[*] Switching cancelled by user.")
    print()

def main():
    parser = argparse.ArgumentParser(
        description="AirLink – Smart Wi-Fi Optimizer (Open-Source, No Database)"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Serve command (dashboard)
    serve_parser = subparsers.add_parser("serve", help="Launch the localhost web dashboard (Default)")
    serve_parser.add_argument("--host", default=SERVER_HOST, help="Host address (default: 127.0.0.1)")
    serve_parser.add_argument("--port", type=int, default=SERVER_PORT, help="Port (default: 8000)")

    # Status command
    subparsers.add_parser("status", help="Show current active Wi-Fi link status")

    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan Wi-Fi and group same-SSID candidates")
    scan_parser.add_argument("--ssid", default=None, help="Target SSID filter")
    scan_parser.add_argument("--no-rescan", action="store_true", help="Use cached Wi-Fi scan results")

    # Switch command
    switch_parser = subparsers.add_parser("switch", help="Switch connection to a specific candidate BSSID")
    switch_parser.add_argument("bssid", help="Target Access Point BSSID")
    switch_parser.add_argument("--ssid", default=None, help="Target SSID")

    # Roam command
    roam_parser = subparsers.add_parser("roam", help="Clear BSSID lock and restore automatic AP roaming")
    roam_parser.add_argument("--ssid", default=None, help="Target SSID")

    # Test command
    subparsers.add_parser("test", help="Measure live performance on active connection")

    # Auto-select command
    auto_parser = subparsers.add_parser("auto-select", help="Evaluate candidates and recommend best AP")
    auto_parser.add_argument("--ssid", default=None, help="Target SSID")

    args = parser.parse_args()

    # Default to serve when no command is passed
    if not args.command or args.command == "serve":
        cmd_serve(args if hasattr(args, "host") else argparse.Namespace(host=SERVER_HOST, port=SERVER_PORT))
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "scan":
        cmd_scan(args)
    elif args.command == "switch":
        cmd_switch(args)
    elif args.command == "roam":
        cmd_roam(args)
    elif args.command == "test":
        cmd_test(args)
    elif args.command == "auto-select":
        cmd_auto_select(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
