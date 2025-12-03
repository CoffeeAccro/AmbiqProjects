#ifndef COINES_APOLLO3_H
#define COINES_APOLLO3_H

#include <stdint.h>
#include "bme68x.h"


// === I2C wrapper functions ===
int8_t coines_i2c_write(uint8_t dev_addr, uint8_t reg_addr, const uint8_t *reg_data, uint16_t len);
int8_t coines_i2c_read(uint8_t dev_addr, uint8_t reg_addr, uint8_t *reg_data, uint16_t len);

int8_t bme68x_apollo3_i2c_read(uint8_t reg_addr, uint8_t *reg_data, uint32_t len, void *intf_ptr);
int8_t bme68x_apollo3_i2c_write(uint8_t reg_addr, const uint8_t *reg_data, uint32_t len, void *intf_ptr);
void bme68x_apollo3_delay_us(uint32_t period, void *intf_ptr);

// === Optional init/deinit for embedded targets ===
int16_t coines_initialize_sensor_interface(void);
int16_t coines_deinit_comm_interface(void);

#endif // COINES_APOLLO3_H









