#!/usr/bin/env python3
"""
Test UART connection to see if we can receive data
"""
import serial
import time

def test_uart_connection():
    """Test UART connection and data reception"""
    port = "COM34"
    baudrate = 115200
    timeout = 0.2
    
    print(f"Testing UART connection on {port} at {baudrate} baud...")
    
    try:
        with serial.Serial(port, baudrate, timeout=timeout) as ser:
            print(f"✅ UART port {port} opened successfully")
            print("Waiting for data (press Ctrl+C to stop)...")
            
            start_time = time.time()
            line_count = 0
            
            while time.time() - start_time < 10:  # Test for 10 seconds
                try:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        line_count += 1
                        print(f"[{line_count:3d}] {line}")
                except Exception as e:
                    print(f"Error reading UART: {e}")
                    break
                    
            print(f"\nReceived {line_count} lines in 10 seconds")
            
    except Exception as e:
        print(f"❌ Failed to open UART port {port}: {e}")

if __name__ == "__main__":
    test_uart_connection()

