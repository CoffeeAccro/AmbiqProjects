#!/usr/bin/env python3
"""
Test script to verify UART pattern detection logic
"""
import re

def test_uart_patterns():
    """Test the UART pattern detection logic"""
    
    # UART patterns from config
    uart_start_patterns = [
        "Deepersleep",
        "Deepsleep", 
        "Deepersleep Example",
        "Deepsleep Example",
        "Low power mode",
        "Sleep mode",
        "Deep sleep",
        "Power down",
        "Entering low power",
        "System entering sleep",
        "Example"
    ]
    
    # Compile patterns for efficiency
    compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in uart_start_patterns]
    
    # Test UART lines that should match
    test_lines = [
        "Deepersleep Example",
        "Deepsleep Example", 
        "Low power mode detected",
        "Entering deep sleep",
        "System entering sleep mode",
        "Power down sequence",
        "Deep sleep activated",
        "Example output"
    ]
    
    print("Testing UART pattern detection...")
    print("Patterns to match:")
    for i, pattern in enumerate(uart_start_patterns):
        print(f"  {i}: '{pattern}'")
    print()
    
    print("Testing UART lines:")
    for line in test_lines:
        print(f"Testing: '{line}'")
        for i, compiled_pattern in enumerate(compiled_patterns):
            if compiled_pattern.search(line):
                print(f"  ✅ MATCH: Pattern {i} ('{uart_start_patterns[i]}')")
                break
        else:
            print(f"  ❌ NO MATCH")
        print()

if __name__ == "__main__":
    test_uart_patterns()

