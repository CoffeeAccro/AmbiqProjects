#!/usr/bin/env python3
import argparse, os, sys, subprocess, time, datetime as dt, re, threading, queue, pathlib, json
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
import yaml
import pandas as pd

# UART (optional)
try:
    import serial  # pyserial
except Exception:
    serial = None

# Joulescope (required for measurements)
try:
    import numpy as np
    import joulescope
except Exception as e:
    joulescope = None

# ------------------------ Utilities ------------------------

def ts():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def ensure_dir(p: pathlib.Path):
    p.mkdir(parents=True, exist_ok=True)

def infer_jlink_exe(explicit: str) -> str:
    if explicit:
        return explicit
    if os.name == "nt":
        return "JLink.exe"
    return "JLinkExe"

def jlink_command_file_text(cfg: dict, commands: List[str]) -> str:
    """
    Build a J-Link Commander batch file with connect params then caller commands.
    """
    lines = []
    sn = (cfg.get("serial_number") or "").strip()
    if sn:
        lines.append(f"SelectEmuBySN {sn}")

    dev = cfg["device"]
    tif = cfg.get("interface", "SWD")
    spd = cfg.get("speed_khz", 4000)
    lines += [
        f"device {dev}",
        f"if {tif}",
        f"speed {spd}",
        "connect",
    ]
    lines += commands
    lines.append("q")
    return "\n".join(lines) + "\n"

JLINK_DEVICE_RE = re.compile(r"Device\s+['\"]([^'\"]+)['\"]\s+selected", re.IGNORECASE)
JLINK_SN_RE     = re.compile(r"S/N:\s*([0-9]+)", re.IGNORECASE)

def parse_jlink_session_info(text: str) -> Dict[str, str]:
    d = {}
    m = JLINK_DEVICE_RE.search(text)
    if m:
        d["segger_device_selected"] = m.group(1)
    m = JLINK_SN_RE.search(text)
    if m:
        d["jlink_serial_detected"] = m.group(1)
    return d

# ------------------------ UART capture ------------------------

class UartLogger(threading.Thread):
    def __init__(self, port: str, baud: int, timeout: float, log_path: pathlib.Path):
        super().__init__(daemon=True)
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.log_path = log_path
        self._stop = threading.Event()
        self._lines: List[str] = []
        self._err: Optional[str] = None

    def run(self):
        if serial is None or not self.port:
            return
        try:
            with serial.Serial(self.port, self.baud, timeout=self.timeout) as ser, self.log_path.open("w", encoding="utf-8", errors="replace") as f:
                while not self._stop.is_set():
                    try:
                        line = ser.readline()
                        if not line:
                            continue
                        s = line.decode(errors="replace")
                        f.write(s)
                        self._lines.append(s.rstrip("\r\n"))
                    except Exception as e:
                        self._err = str(e)
                        break
        except Exception as e:
            self._err = f"open_error: {e}"

    def stop(self):
        self._stop.set()

    @property
    def lines(self) -> List[str]:
        return list(self._lines)

    @property
    def error(self) -> Optional[str]:
        return self._err

# ------------------------ Joulescope capture ------------------------

class JoulescopeStats:
    """
    Uses the 'statistics' callback to compute time-weighted means and accumulators.
    """
    def __init__(self):
        self.sum_i = 0.0
        self.sum_v = 0.0
        self.sum_p = 0.0
        self.t = 0.0
        self.energy_j = 0.0
        self.charge_c = 0.0
        self.last = None

    def cb(self, data: Dict[str, Any]):
        try:
            delta = float(data["time"]["delta"]["value"])
            i_mu = float(data["signals"]["current"]["µ"]["value"])
            v_mu = float(data["signals"]["voltage"]["µ"]["value"])
            p_mu = float(data["signals"]["power"]["µ"]["value"])
            self.sum_i += i_mu * delta
            self.sum_v += v_mu * delta
            self.sum_p += p_mu * delta
            self.t += delta
            acc = data.get("accumulators", {})
            self.energy_j = float(acc.get("energy", {}).get("value", self.energy_j))
            self.charge_c = float(acc.get("charge", {}).get("value", self.charge_c))
            self.last = data
        except Exception:
            pass

    def means(self):
        if self.t <= 0:
            return dict(i_mean=0.0, v_mean=0.0, p_mean=0.0)
        return dict(i_mean=self.sum_i / self.t, v_mean=self.sum_v / self.t, p_mean=self.sum_p / self.t)

def run_joulescope_capture(seconds: float) -> Dict[str, float]:
    if joulescope is None:
        return dict(i_mean=float("nan"), v_mean=float("nan"),
                    p_mean=float("nan"), energy_j=float("nan"), charge_c=float("nan"))
    stats = JoulescopeStats()
    try:
        with joulescope.scan_require_one(config='auto') as js:
            js.statistics_accumulators_clear()
            js.statistics_callback_register(stats.cb)
            js.start()
            try:
                time.sleep(seconds)
            finally:
                js.stop()
                js.statistics_callback_unregister(stats.cb)
        m = stats.means()
        return dict(i_mean=m["i_mean"], v_mean=m["v_mean"], p_mean=m["p_mean"],
                    energy_j=stats.energy_j, charge_c=stats.charge_c)
    except Exception as e:
        print(f"    ❌ Joulescope error: {e}")
        return dict(i_mean=float("nan"), v_mean=float("nan"),
                    p_mean=float("nan"), energy_j=float("nan"), charge_c=float("nan"))

def joulescope_enable_power() -> bool:
    """
    Enable power output on the Joulescope.
    
    Returns:
        bool: True if power was enabled successfully, False otherwise
    """
    if joulescope is None:
        print(f"    ❌ Joulescope not available for power enable")
        return False
    
    try:
        with joulescope.scan_require_one(config='auto') as js:
            print(f"    ⚡ Enabling Joulescope power output...")
            
            # Enable power output (set to 'on')
            js.parameter_set('sensor_power', 'on')
            time.sleep(0.5)  # Give time for power to stabilize
            
            print(f"    ✅ Joulescope power enabled")
            return True
            
    except Exception as e:
        print(f"    ❌ Joulescope power enable failed: {e}")
        return False

def joulescope_reset(io_pin: int = 0, reset_duration: float = 0.1) -> bool:
    """
    Trigger a reset using Joulescope GPO pin.
    
    Args:
        io_pin: GPO pin number to use for reset (0 or 1)
        reset_duration: Duration to hold reset low in seconds (default: 0.1)
    
    Returns:
        bool: True if reset was successful, False otherwise
    """
    if joulescope is None:
        print(f"    ❌ Joulescope not available for IO reset")
        return False
    
    if io_pin not in [0, 1]:
        print(f"    ❌ Invalid IO pin {io_pin}. Must be 0 or 1")
        return False
    
    try:
        with joulescope.scan_require_one(config='auto') as js:
            print(f"    🔄 Triggering reset via Joulescope GPO{io_pin}...")
            
            # Set GPO pin high (1) initially
            js.parameter_set(f'gpo{io_pin}', 1)
            time.sleep(0.01)  # Small delay
            
            # Pull GPO pin low (0) for reset
            js.parameter_set(f'gpo{io_pin}', 0)
            time.sleep(reset_duration)  # Hold reset low
            
            # Release reset (set high again)
            js.parameter_set(f'gpo{io_pin}', 1)
            time.sleep(0.01)  # Small delay
            
            print(f"    ✅ Reset triggered successfully")
            return True
            
    except Exception as e:
        print(f"    ❌ Joulescope IO reset failed: {e}")
        return False

# ------------------------ J-Link operations ------------------------

def run_jlink_batch(jlink_exe: str, jlink_cfg: dict, batch_text: str, log_path: pathlib.Path) -> subprocess.CompletedProcess:
    cmd_file = log_path.with_suffix(".jlink")
    cmd_file.write_text(batch_text, encoding="utf-8")
    args = [jlink_exe]
    if jlink_cfg.get("serial_number"):
        args += ["-SelectEmuBySN", str(jlink_cfg["serial_number"])]
    if jlink_cfg.get("device"):
        args += ["-Device", str(jlink_cfg["device"])]
    if jlink_cfg.get("interface") in ("SWD", "JTAG"):
        args += ["-If", str(jlink_cfg["interface"])]
    if jlink_cfg.get("speed_khz"):
        args += ["-Speed", str(jlink_cfg["speed_khz"])]
    args += ["-CommandFile", str(cmd_file)]
    cp = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log_path.write_text(cp.stdout, encoding="utf-8", errors="replace")
    return cp

def erase_flash(jlink_exe: str, jlink_cfg: dict, log_path: pathlib.Path) -> Dict[str, Any]:
    """
    Erase the flash memory of the target using J-Link Commander.
    """
    batch = jlink_command_file_text(jlink_cfg, [
        "si 1",  # SWD interface
        "speed 1000",  # Set speed
        "device AP510L",  # Set device
        "connect",  # Connect to target
        "erase",  # Erase flash memory
    ])
    
    print(f"    🗑️ J-Link Commander erasing flash...")
    cp = run_jlink_batch(jlink_exe, jlink_cfg, batch, log_path)
    
    # Parse results
    info = parse_jlink_session_info(cp.stdout)
    ok = "Erasing done" in cp.stdout
    
    if ok:
        print(f"    ✅ Flash erase successful")
    else:
        print(f"    ❌ Flash erase failed (return code: {cp.returncode})")
    
    return dict(ok=ok, returncode=cp.returncode, info=info, raw_log=str(log_path))

def flash_binary(jlink_exe: str, jlink_cfg: dict, bin_path: pathlib.Path, log_path: pathlib.Path) -> Dict[str, Any]:
    """
    Flash a binary to the target using J-Link Commander.
    """
    addr = jlink_cfg["load_address"]
    batch = jlink_command_file_text(jlink_cfg, [
        "si 1",  # SWD interface
        "speed 1000",  # Set speed
        "device AP510L",  # Set device
        "connect",  # Connect to target
        f'loadfile "{bin_path.as_posix()}", {addr}',
        "h"  # Halt
    ])
    
    print(f"    🔧 J-Link Commander programming...")
    cp = run_jlink_batch(jlink_exe, jlink_cfg, batch, log_path)
    
    # Parse results without showing verbose output
    info = parse_jlink_session_info(cp.stdout)
    ok = ("Verified OK" in cp.stdout) or ("O.K." in cp.stdout and "verify" in cp.stdout.lower())
    
    # Debug: Print J-Link info
    print(f"    🔍 J-Link Debug Info:")
    print(f"        Device: {info.get('segger_device_selected', 'Not found')}")
    print(f"        Serial: {info.get('jlink_serial_detected', 'Not found')}")
    
    if ok:
        print(f"    ✅ Programming successful")
    else:
        print(f"    ❌ Programming failed (return code: {cp.returncode})")
    
    return dict(ok=ok, returncode=cp.returncode, info=info, raw_log=str(log_path))

def reset_and_go(jlink_exe: str, jlink_cfg: dict, log_path: pathlib.Path) -> Dict[str, Any]:
    batch = jlink_command_file_text(jlink_cfg, [
        "r",  # reset
        "g",  # go
    ])
    print(f"    🔄 Resetting and starting program...")
    print(f"    📝 J-Link commands: {batch.replace(chr(10), '; ')}")
    cp = run_jlink_batch(jlink_exe, jlink_cfg, batch, log_path)
    print(f"    📊 J-Link return code: {cp.returncode}")
    if cp.returncode != 0:
        print(f"    ⚠️ J-Link stderr: {cp.stderr.decode('utf-8', errors='ignore')[:200]}...")
    return dict(returncode=cp.returncode, raw_log=str(log_path))


# ------------------------ Main harness ------------------------

@dataclass
class TestResult:
    timestamp: str
    binary: str
    flash_ok: bool
    jlink_device: str
    jlink_sn: str
    uart_log: str
    uart_error: str
    js_duration_s: float
    uA: float              # js_i_mean_A converted to microamps
    Voltage: float         # js_v_mean_V
    js_p_mean_W: float
    js_energy_J: float
    js_charge_C: float
    coremark_score: str    # CoreMark 1.0 score (e.g., "753.471191")
    gcc_version: str       # GCC version (e.g., "GCC 13.2.1 20231009")
    optimization: str      # Optimization flags (e.g., "-oMax")
    uart_match_time_s: float  # seconds from GO until the match was seen

def summarize_uart(lines: List[str], max_lines: int = 5) -> str:
    if not lines:
        return ""
    pick = [ln for ln in lines if ln.strip()][:max_lines]
    return " | ".join(pick)

def parse_coremark_output(lines: List[str]) -> Dict[str, str]:
    """Parse CoreMark output to extract score, GCC version, and optimization flags."""
    result = {
        "coremark_score": "",
        "gcc_version": "",
        "optimization": ""
    }
    
    for line in lines:
        # Look for CoreMark 1.0 score pattern
        if "CoreMark 1.0 :" in line:
            # Extract score from pattern like "CoreMark 1.0 : 753.471191 / GCC 13.2.1 20231009 flags: -oMax / STACK"
            parts = line.split("CoreMark 1.0 :")
            if len(parts) > 1:
                score_part = parts[1].strip()
                # Extract score (first number)
                score_match = re.search(r'^([0-9]+(?:\.[0-9]+)?)', score_part)
                if score_match:
                    result["coremark_score"] = score_match.group(1)
                
                # Extract GCC version
                gcc_match = re.search(r'GCC ([0-9]+\.[0-9]+\.[0-9]+ [0-9]+)', score_part)
                if gcc_match:
                    result["gcc_version"] = f"GCC {gcc_match.group(1)}"
                
                # Extract optimization flags
                flags_match = re.search(r'flags: ([^/]+)', score_part)
                if flags_match:
                    result["optimization"] = flags_match.group(1).strip()
    
    return result


def run_suite(config_path: str, custom_tab_name: str = None):
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    bins_dir = pathlib.Path(cfg["binaries_dir"]).resolve()
    out_dir = pathlib.Path(cfg.get("output_dir", "./results")).resolve()
    logs_dir = out_dir / "logs"
    ensure_dir(out_dir); ensure_dir(logs_dir)

    jlink_cfg = cfg["jlink"]
    jlink_exe = infer_jlink_exe(jlink_cfg.get("exe_path", ""))

    uart_cfg = cfg.get("uart", {})
    uart_port = (uart_cfg.get("port") or "").strip()
    uart_baud = int(uart_cfg.get("baudrate", 115200))
    uart_timeout = float(uart_cfg.get("timeout_s", 0.2))

    # Timing/behavior controls
    timing_cfg = cfg.get("timing", {})
    start_delay_s   = float(timing_cfg.get("start_delay_s", 5.0))
    js_window_s     = float(timing_cfg.get("js_window_s", 1.0))
    uart_timeout_s  = float(timing_cfg.get("uart_end_timeout_s", 600.0))

    behavior = cfg.get("behavior", {})
    require_uart_match = bool(behavior.get("require_uart_match", True))
    on_uart_timeout    = (behavior.get("on_uart_timeout", "abort") or "abort").lower()
    
    # Joulescope reset configuration
    joulescope_reset_cfg = cfg.get("joulescope_reset", {})
    use_joulescope_reset = bool(joulescope_reset_cfg.get("enabled", False))
    reset_io_pin = int(joulescope_reset_cfg.get("io_pin", 0))
    reset_duration = float(joulescope_reset_cfg.get("reset_duration_s", 0.1))

    uart_end_pattern = re.compile(cfg.get("uart_end_pattern", r"CM/MHz\s*=\s*([0-9]+(?:\.[0-9]+)?)"))
    abort_on_flash_fail = bool(cfg.get("abort_on_flash_fail", True))

    bin_paths = sorted([p for p in bins_dir.glob("*.bin")])
    if not bin_paths:
        print(f"[{ts()}] No .bin files found in {bins_dir}")
        sys.exit(2)

    # Prompt for tab name if not provided via command line
    if not custom_tab_name:
        try:
            print(f"\n[{ts()}] Excel Spreadsheet Tab Name")
            print("Enter a custom tab name for this test run, or press Enter for default timestamp:")
            user_input = input("Tab name: ").strip()
            if user_input:
                custom_tab_name = user_input
                print(f"Using custom tab name: '{custom_tab_name}'")
            else:
                print("Using default timestamp-based tab name")
        except (EOFError, KeyboardInterrupt):
            print("\nUsing default timestamp-based tab name")
            custom_tab_name = None

    results: List[TestResult] = []

    print(f"[{ts()}] Found {len(bin_paths)} binaries in {bins_dir}")
    
    # Erase flash once at the start of the test run
    if bin_paths:
        erase_log = logs_dir / "initial_erase.log"
        print(f"[{ts()}] === Initial Flash Erase ===")
        erase_res = erase_flash(jlink_exe, jlink_cfg, erase_log)
        if not erase_res["ok"]:
            print(f"[{ts()}] ⚠️ Warning: Initial erase failed, but continuing with tests...")
        print(f"[{ts()}] === End Initial Flash Erase ===")
    
    # Enable Joulescope power before starting tests
    print(f"[{ts()}] === Enabling Joulescope Power ===")
    power_enabled = joulescope_enable_power()
    if not power_enabled:
        print(f"[{ts()}] ⚠️ Warning: Joulescope power enable failed, but continuing with tests...")
    print(f"[{ts()}] === End Power Enable ===")
    
    for b in bin_paths:
        tag = b.stem
        print(f"[{ts()}] === Test: {tag} ===")

        # 1) Flash
        flash_log = logs_dir / f"{tag}_flash.log"
        flash_res = flash_binary(jlink_exe, jlink_cfg, b, flash_log)
        print(f"    Flash return {flash_res['returncode']} (ok={flash_res['ok']})")

        if abort_on_flash_fail and not flash_res["ok"]:
            print(f"    Flash failed and abort_on_flash_fail=True. Skipping measurement.")
            results.append(TestResult(
                timestamp=ts(), binary=b.name, flash_ok=False,
                jlink_device=flash_res["info"].get("segger_device_selected",""),
                jlink_sn=flash_res["info"].get("jlink_serial_detected",""),
                uart_log="", uart_error="",
                js_duration_s=0.0, uA=float("nan"), Voltage=float("nan"),
                js_p_mean_W=float("nan"), js_energy_J=float("nan"), js_charge_C=float("nan"),
                coremark_score="", gcc_version="", optimization="",
                uart_match_time_s=float("nan"),
            ))
            # move to next binary
            continue

        # 2) Start UART logging (gate depends on this)
        uart_log = logs_dir / f"{tag}_uart.log"
        uart_logger = None
        if uart_port:
            if serial is None:
                print("    pyserial not installed; skipping UART capture (cannot gate on UART).")
            else:
                print(f"    🔌 Starting UART capture on {uart_port} at {uart_baud} baud")
                # Check if port exists
                try:
                    available_ports = [port.device for port in serial.tools.list_ports.comports()]
                    print(f"    📋 Available ports: {available_ports}")
                    if uart_port not in available_ports:
                        print(f"    ⚠️ Warning: {uart_port} not found in available ports!")
                except Exception as e:
                    # Silently handle the error to avoid cluttering output
                    pass
                
                uart_logger = UartLogger(uart_port, uart_baud, uart_timeout, uart_log)
                uart_logger.start()
                time.sleep(0.2)
                # Check if UART logger started successfully
                if uart_logger.error:
                    print(f"    ❌ UART error: {uart_logger.error}")
                else:
                    print(f"    ✅ UART logger started successfully")
        else:
            print("    ⚠️ No UART port configured in config.yaml")

        # 3) Program + Reset + Go
        run_log = logs_dir / f"{tag}_run.log"
        
        # Clear UART buffer to ignore any old messages
        if uart_logger:
            uart_logger.lines.clear()
            print(f"    🧹 Cleared UART buffer, waiting for fresh data...")
            # Get the line count immediately after clearing (should be 0)
            initial_line_count = len(uart_logger.lines)
        
        t_go = time.time()
        
        # Wait for programming to complete before resetting
        print(f"    ⏳ Waiting for programming to complete...")
        time.sleep(2.0)  # Give J-Link time to fully complete programming
        
        # Perform reset
        if use_joulescope_reset:
            print(f"    🔄 Using Joulescope IO reset (pin {reset_io_pin})...")
            reset_success = joulescope_reset(reset_io_pin, reset_duration)
            if not reset_success:
                print(f"    ⚠️ Joulescope reset failed, falling back to manual reset")
                print(f"    🔴 Press the physical RESET button on the board now!")
                time.sleep(5.0)
            else:
                time.sleep(2.0)  # Shorter delay after automatic reset
        else:
            print(f"    🔴 Press the physical RESET button on the board now!")
            time.sleep(5.0)

        # 4) Wait for CoreMark to start after physical reset, then measure power
        js_metrics: Dict[str, float] = {}
        
        if uart_logger:
            
            start_deadline = t_go + 30.0  # 30s timeout to find start message
            
            # Wait for CoreMark to start (look for NEW message after physical reset)
            coremark_start_time = None
            while time.time() < start_deadline:
                lines_snapshot = uart_logger.lines
                # Only check lines that came after the physical reset delay
                new_lines = lines_snapshot[initial_line_count:]
                
                for ln in reversed(new_lines[-50:]):  # Check recent new lines
                    if "Ambiq Micro Coremark running" in ln:
                        coremark_start_time = time.time()
                        print(f"    ✅ CoreMark started")
                        break
                if coremark_start_time:
                    break
                time.sleep(0.1)
            
            # Always attempt power measurement
            if coremark_start_time:
                # Wait 5 seconds after CoreMark starts, then measure for 3 seconds
                time.sleep(5.0)
                print(f"    ⚡ Measuring power...")
            else:
                # CoreMark start not detected, wait a bit then measure anyway
                print(f"    ⚠️ CoreMark start not detected, measuring power anyway...")
                time.sleep(2.0)
                print(f"    ⚡ Measuring power...")
            
            try:
                js_metrics = run_joulescope_capture(3.0)  # 3 second measurement
                
                # Display power measurements
                if js_metrics and not all(v == float("nan") for v in js_metrics.values()):
                    current_ua = js_metrics.get("i_mean", 0) * 1000000
                    voltage_v = js_metrics.get("v_mean", 0)
                    power_mw = js_metrics.get("p_mean", 0) * 1000
                    print(f"    📊 {tag}: {current_ua:.0f}µA @ {voltage_v:.3f}V = {power_mw:.2f}mW")
                else:
                    print(f"    📊 {tag}: No power data")
                    
            except Exception as e:
                print(f"    ❌ Joulescope error: {e}")
                js_metrics = dict(i_mean=float("nan"), v_mean=float("nan"),
                                p_mean=float("nan"), energy_j=float("nan"), charge_c=float("nan"))
        else:
            print(f"    ⚠️ No UART logger available")
            js_metrics = dict(i_mean=float("nan"), v_mean=float("nan"),
                            p_mean=float("nan"), energy_j=float("nan"), charge_c=float("nan"))
        

        # 5) Gate on UART "CM/MHz=<num>" and parse additional data
        cm_value = ""
        match_time_s = float("nan")
        coremark_data = {"coremark_score": "", "gcc_version": "", "optimization": ""}
        # swo_data already captured above
        deadline = t_go + uart_timeout_s

        if uart_logger:
            print(f"    🔍 Waiting for CoreMark completion...")
            last_status_time = time.time()
            while True:
                lines_snapshot = uart_logger.lines
                # scan latest chunk for speed
                for ln in reversed(lines_snapshot[-400:]):
                    m = uart_end_pattern.search(ln)
                    if m:
                        cm_value = m.group(1)
                        match_time_s = time.time() - t_go
                        print(f"    ✅ UART gate: CM/MHz={cm_value} at t={match_time_s:.2f}s")
                        # Parse CoreMark data from UART lines
                        coremark_data = parse_coremark_output(lines_snapshot)
                        
                        # Debug: Print parsed data
                        print(f"    🔍 Parsed CoreMark data: {coremark_data}")
                        
                        break
                if cm_value:
                    break
                if time.time() >= deadline:
                    msg = f"⏱️ UART gate not seen within {uart_timeout_s:.1f}s."
                    print("    " + msg)
                    # Debug: show recent UART lines to help diagnose
                    recent_lines = lines_snapshot[-10:] if lines_snapshot else []
                    print(f"    📝 Recent UART lines: {recent_lines}")
                    if require_uart_match and on_uart_timeout == "abort":
                        # Stop UART logger before exit
                        uart_logger.stop(); uart_logger.join()
                        # Record partial result
                        results.append(TestResult(
                            timestamp=ts(), binary=b.name, flash_ok=bool(flash_res["ok"]),
                            jlink_device=flash_res["info"].get("segger_device_selected",""),
                            jlink_sn=flash_res["info"].get("jlink_serial_detected",""),
                            uart_log=str(uart_log if uart_port else ""),
                            uart_error=(uart_logger.error or "") if uart_logger else "",
                            js_duration_s=js_window_s,
                            uA=float(js_metrics.get("i_mean", float("nan"))) * 1000000,  # Convert to microamps
                            Voltage=float(js_metrics.get("v_mean", float("nan"))),
                            js_p_mean_W=float(js_metrics.get("p_mean", float("nan"))),
                            js_energy_J=float(js_metrics.get("energy_j", float("nan"))),
                            js_charge_C=float(js_metrics.get("charge_c", float("nan"))),
                            coremark_score="",
                            gcc_version="",
                            optimization="",
                            uart_match_time_s=float("nan"),
                        ))
                        # Write what we have and exit
                        df = pd.DataFrame([asdict(r) for r in results])
                        ensure_dir(out_dir)
                        df.to_csv(out_dir / "summary.csv", index=False)
                        
                        # Create tab name for this complete test run
                        if custom_tab_name:
                            # Use custom name, clean it for Excel sheet name requirements
                            tab_name = custom_tab_name.replace('/', '_').replace('\\', '_').replace(':', '_').replace('*', '_').replace('?', '_').replace('[', '_').replace(']', '_')
                            # Excel sheet names are limited to 31 characters
                            if len(tab_name) > 31:
                                tab_name = tab_name[:31]
                        else:
                            # Use timestamp as default
                            tab_name = f"Run_{dt.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
                        
                        xlsx = out_dir / "results.xlsx"
                        
                        # Check if Excel file already exists to append new sheet
                        if xlsx.exists():
                            # Read existing Excel file to check if sheet exists
                            try:
                                existing_sheets = pd.read_excel(xlsx, sheet_name=None)
                                if tab_name in existing_sheets:
                                    # Sheet exists, append with Test 2, Test 3, etc. header
                                    existing_df = existing_sheets[tab_name]
                                    
                                    # Find the next test number
                                    test_number = 2
                                    while f"Test {test_number}" in existing_df.columns:
                                        test_number += 1
                                    
                                    # Add test number header to new data
                                    df_with_header = df.copy()
                                    df_with_header.insert(0, f"Test {test_number}", f"Test {test_number}")
                                    
                                    # Append to existing sheet
                                    with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="overlay") as w:
                                        # Write existing data
                                        existing_df.to_excel(w, index=False, sheet_name=tab_name)
                                        # Write new data below
                                        df_with_header.to_excel(w, index=False, sheet_name=tab_name, startrow=len(existing_df) + 2)
                                        
                                    print(f"    📊 Appended Test {test_number} data to existing sheet '{tab_name}'")
                                else:
                                    # Sheet doesn't exist, create new sheet
                                    with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                                        df.to_excel(w, index=False, sheet_name=tab_name)
                                    print(f"    📊 Created new sheet '{tab_name}'")
                            except Exception as e:
                                print(f"    ⚠️ Error reading existing Excel file: {e}")
                                # Fallback: create new sheet
                                with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                                    df.to_excel(w, index=False, sheet_name=tab_name)
                        else:
                            # Create new Excel file with first sheet using xlsxwriter
                            with pd.ExcelWriter(xlsx, engine="xlsxwriter") as w:
                                # Write new sheet for this complete test run
                                df.to_excel(w, index=False, sheet_name=tab_name)
                            print(f"    📊 Created new Excel file with sheet '{tab_name}'")
                        sys.exit(1)
                    # else: continue to next .bin after logging
                    break
                
                # Show progress every 10 seconds
                current_time = time.time()
                if current_time - last_status_time >= 10.0:
                    elapsed = current_time - t_go
                    remaining = deadline - current_time
                    print(f"    ⏳ {elapsed:.1f}s elapsed, {remaining:.1f}s remaining...")
                    last_status_time = current_time
                
                time.sleep(0.1)
        else:
            # No UART logger => cannot gate; proceed and warn
            print("    ⚠️ No UART port configured; skipping UART gate.")

        # 6) Stop UART logging
        if uart_logger:
            uart_logger.stop()
            uart_logger.join()

        # 7) Append row for this binary
        uart_err = (uart_logger.error or "") if uart_logger else ""

        results.append(TestResult(
            timestamp=ts(), binary=b.name, flash_ok=bool(flash_res["ok"]),
            jlink_device=flash_res["info"].get("segger_device_selected",""),
            jlink_sn=flash_res["info"].get("jlink_serial_detected",""),
            uart_log=str(uart_log if uart_port else ""),
            uart_error=uart_err,
            js_duration_s=js_window_s,
            uA=float(js_metrics.get("i_mean", float("nan"))) * 1000000,  # Convert to microamps
            Voltage=float(js_metrics.get("v_mean", float("nan"))),
            js_p_mean_W=float(js_metrics.get("p_mean", float("nan"))),
            js_energy_J=float(js_metrics.get("energy_j", float("nan"))),
            js_charge_C=float(js_metrics.get("charge_c", float("nan"))),
            coremark_score=coremark_data.get("coremark_score", ""),
            gcc_version=coremark_data.get("gcc_version", ""),
            optimization=coremark_data.get("optimization", ""),
            uart_match_time_s=match_time_s,
        ))
        
        # Print test completion indicator
        print(f"[{ts()}] === End Test: {tag} ===")

    # Write spreadsheet & CSV after all binaries complete
    df = pd.DataFrame([asdict(r) for r in results])
    summary_csv = out_dir / "summary.csv"
    df.to_csv(summary_csv, index=False)

    # Create tab name for this complete test run
    if custom_tab_name:
        # Use custom name, clean it for Excel sheet name requirements
        tab_name = custom_tab_name.replace('/', '_').replace('\\', '_').replace(':', '_').replace('*', '_').replace('?', '_').replace('[', '_').replace(']', '_')
        # Excel sheet names are limited to 31 characters
        if len(tab_name) > 31:
            tab_name = tab_name[:31]
    else:
        # Use timestamp as default
        tab_name = f"Run_{dt.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"

    xlsx = out_dir / "results.xlsx"
    
    # Check if Excel file already exists to append new sheet
    if xlsx.exists():
        # Read existing Excel file to check if sheet exists
        try:
            existing_sheets = pd.read_excel(xlsx, sheet_name=None)
            if tab_name in existing_sheets:
                # Sheet exists, append with Test 2, Test 3, etc. header
                existing_df = existing_sheets[tab_name]
                
                # Find the next test number
                test_number = 2
                while f"Test {test_number}" in existing_df.columns:
                    test_number += 1
                
                # Add test number header to new data
                df_with_header = df.copy()
                df_with_header.insert(0, f"Test {test_number}", f"Test {test_number}")
                
                # Append to existing sheet
                with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="overlay") as w:
                    # Write existing data
                    existing_df.to_excel(w, index=False, sheet_name=tab_name)
                    # Write new data below
                    df_with_header.to_excel(w, index=False, sheet_name=tab_name, startrow=len(existing_df) + 2)
                    
                print(f"    📊 Appended Test {test_number} data to existing sheet '{tab_name}'")
            else:
                # Sheet doesn't exist, create new sheet
                with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                    df.to_excel(w, index=False, sheet_name=tab_name)
                print(f"    📊 Created new sheet '{tab_name}'")
        except Exception as e:
            print(f"    ⚠️ Error reading existing Excel file: {e}")
            # Fallback: create new sheet
            with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                df.to_excel(w, index=False, sheet_name=tab_name)
    else:
        # Create new Excel file with first sheet using xlsxwriter
        with pd.ExcelWriter(xlsx, engine="xlsxwriter") as w:
            # Write new sheet for this complete test run
            df.to_excel(w, index=False, sheet_name=tab_name)
        print(f"    📊 Created new Excel file with sheet '{tab_name}'")

    print(f"[{ts()}] Wrote {summary_csv}")
    print(f"[{ts()}] Wrote {xlsx}")
    
    # Print summary of all test results in a formatted table
    print(f"\n[{ts()}] === Test Results Summary ===")
    print(f"Excel Tab Name: {tab_name}")
    print()
    
    # Create table data
    table_data = []
    for result in results:
        if not result.flash_ok:
            table_data.append({
                'Test': result.binary.replace('.bin', ''),
                'Status': 'Flash Failed',
                'Current (µA)': 'N/A',
                'Voltage (V)': 'N/A',
                'Power (mW)': 'N/A',
                'CoreMark Score': 'N/A',
                'GCC Version': 'N/A',
                'Optimization': 'N/A'
            })
        else:
            current_ma = result.uA / 1000 if not pd.isna(result.uA) else 0  # Convert from uA to mA
            voltage_v = result.Voltage if not pd.isna(result.Voltage) else 0
            power_mw = result.js_p_mean_W * 1000 if not pd.isna(result.js_p_mean_W) else 0
            coremark_score = result.coremark_score if result.coremark_score else 'N/A'
            gcc_version = result.gcc_version if result.gcc_version else 'N/A'
            optimization = result.optimization if result.optimization else 'N/A'
            
            if current_ma > 0 and voltage_v > 0:
                current_ua = current_ma * 1000  # Convert mA to µA
                table_data.append({
                    'Test': result.binary.replace('.bin', ''),
                    'Status': 'Success',
                    'Current (µA)': f'{current_ua:.0f}',
                    'Voltage (V)': f'{voltage_v:.3f}',
                    'Power (mW)': f'{power_mw:.2f}',
                    'CoreMark Score': coremark_score,
                    'GCC Version': gcc_version,
                    'Optimization': optimization
                })
            else:
                table_data.append({
                    'Test': result.binary.replace('.bin', ''),
                    'Status': 'No Power Data',
                    'Current (µA)': 'N/A',
                    'Voltage (V)': 'N/A',
                    'Power (mW)': 'N/A',
                    'CoreMark Score': coremark_score,
                    'GCC Version': gcc_version,
                    'Optimization': optimization
                })
    
    # Print formatted table
    if table_data:
        # Calculate column widths
        col_widths = {}
        for col in ['Test', 'Status', 'Current (µA)', 'Voltage (V)', 'Power (mW)', 'CoreMark Score', 'GCC Version', 'Optimization']:
            col_widths[col] = max(len(col), max(len(str(row[col])) for row in table_data))
        
        # Print header
        header = ' | '.join(col.ljust(col_widths[col]) for col in ['Test', 'Status', 'Current (µA)', 'Voltage (V)', 'Power (mW)', 'CoreMark Score', 'GCC Version', 'Optimization'])
        print(header)
        print('-' * len(header))
        
        # Print data rows
        for row in table_data:
            data_row = ' | '.join(str(row[col]).ljust(col_widths[col]) for col in ['Test', 'Status', 'Current (µA)', 'Voltage (V)', 'Power (mW)', 'CoreMark Score', 'GCC Version', 'Optimization'])
            print(data_row)
    
    print(f"\n[{ts()}] === End Results Summary ===")

def cleanup_joulescope():
    """Clean up Joulescope connections to prevent timeout errors"""
    try:
        if joulescope is not None:
            # Force cleanup of any remaining connections
            import gc
            gc.collect()
    except Exception:
        pass  # Ignore cleanup errors

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="SEGGER + Joulescope automated CoreMark test harness")
    ap.add_argument("-c", "--config", default="config.yaml", help="Path to config YAML")
    ap.add_argument("-n", "--name", help="Custom name for the Excel tab (default: timestamp)")
    args = ap.parse_args()
    
    try:
        run_suite(args.config, args.name)
    finally:
        cleanup_joulescope()
