#include "am_mcu_apollo.h"
#include "am_util.h"
#include "bme68x_defs.h"
#include <stddef.h>

#define I2C_MODULE              0           // Use IOM0 for I2C
#define BME68X_I2C_ADDR         0x76        // BME680/688 I2C address
#define BME68X_I2C_FREQ         AM_HAL_IOM_400KHZ

static void *g_IomHandle;

const am_hal_gpio_pincfg_t g_i2c0_sda_pinconfig = {
    .uFuncSel       = AM_HAL_PIN_5_M0SCL,
    .eDriveStrength = AM_HAL_GPIO_PIN_DRIVESTRENGTH_12MA,
    .ePullup        = AM_HAL_GPIO_PIN_PULLUP_NONE,
    .eGPOutcfg      = AM_HAL_GPIO_PIN_OUTCFG_PUSHPULL,
    .eGPInput       = AM_HAL_GPIO_PIN_INPUT_ENABLE,
    .eIntDir        = AM_HAL_GPIO_PIN_INTDIR_NONE
};

const am_hal_gpio_pincfg_t g_i2c0_scl_pinconfig = {
    .uFuncSel       = AM_HAL_PIN_6_M0SDAWIR3,
    .eDriveStrength = AM_HAL_GPIO_PIN_DRIVESTRENGTH_12MA,
    .ePullup        = AM_HAL_GPIO_PIN_PULLUP_NONE,
    .eGPOutcfg      = AM_HAL_GPIO_PIN_OUTCFG_PUSHPULL,
    .eGPInput       = AM_HAL_GPIO_PIN_INPUT_ENABLE,
    .eIntDir        = AM_HAL_GPIO_PIN_INTDIR_NONE
};


// Simple I2C write
int8_t coines_i2c_write(uint8_t dev_addr, uint8_t reg_addr, const uint8_t *reg_data, uint16_t len)
{
    uint8_t buffer[1 + len];
    buffer[0] = reg_addr;
    for (int i = 0; i < len; i++)
        buffer[i + 1] = reg_data[i];

    am_hal_iom_transfer_t xfer = {
        .ui32InstrLen = 0,
        .ui32Instr = 0,
        .eDirection = AM_HAL_IOM_TX,
        .ui32NumBytes = len + 1,
        .pui32TxBuffer = (uint32_t *)buffer,
        .pui32RxBuffer = NULL,
        .uPeerInfo.ui32I2CDevAddr = dev_addr,
        .ui32PauseCondition = 0,
        .ui32StatusSetClr   = 0,
        .ui8Priority = 1,
        .ui32StatusSetClr = 0
    };

    return (am_hal_iom_blocking_transfer(g_IomHandle, &xfer) == AM_HAL_STATUS_SUCCESS) ? BME68X_OK : BME68X_E_COM_FAIL;
}

// Simple I2C read
int8_t coines_i2c_read(uint8_t dev_addr, uint8_t reg_addr, uint8_t *reg_data, uint16_t len)
{
    am_hal_iom_transfer_t xfer = {
        .ui32InstrLen = 1,
        .ui32Instr = reg_addr,
        .eDirection = AM_HAL_IOM_RX,
        .ui32NumBytes = len,
        .pui32TxBuffer = NULL,
        .pui32RxBuffer = (uint32_t *)reg_data,
        .uPeerInfo.ui32I2CDevAddr = dev_addr,
        .ui32PauseCondition = 0,
        .ui32StatusSetClr   = 0,
        .ui8Priority = 1,
        .ui32StatusSetClr = 0
    };

    return (am_hal_iom_blocking_transfer(g_IomHandle, &xfer) == AM_HAL_STATUS_SUCCESS) ? BME68X_OK : BME68X_E_COM_FAIL;
}


// Stub functions (optional)
int16_t coines_initialize_sensor_interface(void)
{
    am_hal_iom_config_t iom_config = {
        .eInterfaceMode = AM_HAL_IOM_I2C_MODE,
        .ui32ClockFreq = BME68X_I2C_FREQ,
        .pNBTxnBuf = NULL,
        .ui32NBTxnBufLength = 0
    };

    am_hal_iom_initialize(I2C_MODULE, &g_IomHandle);
    am_hal_iom_power_ctrl(g_IomHandle, AM_HAL_SYSCTRL_WAKE, false);
    am_hal_iom_configure(g_IomHandle, &iom_config);
    am_hal_iom_enable(g_IomHandle);

    // Configure I2C pins manually (e.g., GPIO 25 = SDA, 24 = SCL)
    am_hal_gpio_pinconfig(25, g_i2c0_sda_pinconfig);
    am_hal_gpio_pinconfig(24, g_i2c0_scl_pinconfig);

    return 0;
}

int16_t coines_deinit_comm_interface(void)
{
    am_hal_iom_disable(g_IomHandle);
    am_hal_iom_uninitialize(g_IomHandle);
    return 0;
}

// Wrapper that conforms to Bosch BME68x API
int8_t bme68x_apollo3_i2c_read(uint8_t reg_addr, uint8_t *reg_data, uint32_t len, void *intf_ptr)
{
    uint8_t dev_addr = *(uint8_t *)intf_ptr;
    return coines_i2c_read(dev_addr, reg_addr, reg_data, (uint16_t)len);
}

int8_t bme68x_apollo3_i2c_write(uint8_t reg_addr, const uint8_t *reg_data, uint32_t len, void *intf_ptr)
{
    uint8_t dev_addr = *(uint8_t *)intf_ptr;
    return coines_i2c_write(dev_addr, reg_addr, reg_data, (uint16_t)len);
}

void bme68x_apollo3_delay_us(uint32_t period, void *intf_ptr)
{
    am_util_delay_us(period);
}