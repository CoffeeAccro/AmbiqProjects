#ifndef MCP4921_H
#define MCP4921_H

#include <stdint.h>

// Initializes the MCP4921 driver (IOM, SPI, GPIO)
void mcp4921_init(void);

// Sends a 12-bit value to the DAC
int8_t mcp4921_write(uint16_t dac_value);

#endif // MCP4921_H