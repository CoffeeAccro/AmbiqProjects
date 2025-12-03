# Joulescope IO Reset Control Setup

This document explains how to set up and use the Joulescope IO reset control feature for automated testing.

## Overview

The Joulescope reset control allows you to automatically trigger a reset on your target device using the Joulescope's General Purpose Output (GPO) pins, eliminating the need for manual button presses during testing.

## Hardware Setup

### Joulescope GPO Pins
- **GPO0**: General Purpose Output pin 0
- **GPO1**: General Purpose Output pin 1
- Both pins can be controlled independently
- Output levels: 0V (low) or 3.3V (high)

### Wiring
1. **Connect GPO pin to reset**: Wire one of the Joulescope GPO pins to your target device's reset pin
2. **Pull-up resistor**: Add a pull-up resistor (typically 10kΩ) between the reset pin and VCC
3. **Ground connection**: Ensure proper ground connection between Joulescope and target device

### Example Wiring
```
Joulescope GPO0 ----[10kΩ]---- VCC
                    |
                    +---- Target Device Reset Pin
                    |
                   GND
```

## Software Configuration

### Configuration File
Add the following section to your `config.yaml`:

```yaml
# Joulescope IO Reset Control
joulescope_reset:
  enabled: true              # Set to true to use Joulescope IO reset
  io_pin: 0                  # GPO pin number to use for reset (0 or 1)
  reset_duration_s: 0.1      # Duration to hold reset low in seconds
```

### Parameters
- **`enabled`**: `true` to enable automatic reset, `false` for manual button press
- **`io_pin`**: GPO pin number (0 or 1) to use for reset control
- **`reset_duration_s`**: How long to hold the reset pin low (typically 0.1 seconds)

## Usage

### Running Tests with Automatic Reset
```bash
# Main CoreMark tests with automatic reset
python run_power_test.py -c config.yaml -n "Auto_Reset_Test"

# Low-power tests with automatic reset
python run_lowpower_test.py -c config.yaml -n "Sleep_Auto_Reset"
```

### Testing Reset Function
```bash
# Test the reset functionality directly
python test_joulescope_reset.py
```

## Reset Sequence

When automatic reset is enabled, the following sequence occurs:

1. **Initial State**: GPO pin is set high (3.3V)
2. **Reset Trigger**: GPO pin is pulled low (0V) for the specified duration
3. **Release**: GPO pin is returned to high (3.3V)
4. **Delay**: Short delay to allow target device to stabilize

## Troubleshooting

### Common Issues

1. **"Joulescope not available for IO reset"**
   - Ensure Joulescope is connected and recognized
   - Check that `joulescope` package is installed

2. **"Invalid IO pin X. Must be 0 or 1"**
   - Only GPO0 and GPO1 are available
   - Use `io_pin: 0` or `io_pin: 1` in configuration

3. **Reset not working**
   - Check wiring connections
   - Verify pull-up resistor is present
   - Ensure target device reset pin is active low
   - Try different reset duration (0.05s to 0.2s)

4. **Fallback to manual reset**
   - If Joulescope reset fails, script will prompt for manual button press
   - Check Joulescope connection and permissions

### Debug Information
The script provides detailed status messages:
- `🔄 Triggering reset via Joulescope GPO0...` - Reset in progress
- `✅ Reset triggered successfully` - Reset completed successfully
- `❌ Joulescope IO reset failed: [error]` - Reset failed with error details

## Benefits

- **Fully Automated**: No manual intervention required
- **Consistent Timing**: Precise reset timing every test
- **Reliable**: Automatic fallback if IO control fails
- **Configurable**: Easy to adjust pin and timing parameters
- **Compatible**: Works with both main and low-power test scripts

## Example Configurations

### Basic Setup
```yaml
joulescope_reset:
  enabled: true
  io_pin: 0
  reset_duration_s: 0.1
```

### Alternative Pin
```yaml
joulescope_reset:
  enabled: true
  io_pin: 1
  reset_duration_s: 0.05
```

### Disabled (Manual Reset)
```yaml
joulescope_reset:
  enabled: false
```

## Hardware Compatibility

- **Joulescope JS110**: Full support for GPO0 and GPO1
- **Other Joulescope models**: Check documentation for GPO pin availability
- **Target devices**: Any device with active-low reset pin

## Safety Notes

- Ensure proper electrical isolation if needed
- Use appropriate pull-up resistor values
- Verify target device reset requirements
- Test reset functionality before running full test suites
