#!/usr/bin/env python3
"""
Test script to verify Joulescope IO reset functionality
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from run_power_test import joulescope_reset

def test_joulescope_reset():
    """Test the Joulescope reset function"""
    print("Testing Joulescope GPO reset functionality...")
    print("This will attempt to control GPO pins 0 and 1 on the Joulescope")
    print("Make sure your Joulescope is connected and the reset pin is wired correctly")
    print()
    
    # Test with different parameters
    test_cases = [
        (0, 0.1),  # GPO0, 100ms reset
        (1, 0.05), # GPO1, 50ms reset
    ]
    
    for io_pin, duration in test_cases:
        print(f"Testing GPO{io_pin} with {duration}s reset duration...")
        success = joulescope_reset(io_pin, duration)
        print(f"Result: {'SUCCESS' if success else 'FAILED'}")
        print()

if __name__ == "__main__":
    test_joulescope_reset()
