//*****************************************************************************
//
// Copyright (c) 2024, Ambiq Micro, Inc.
// All rights reserved.
//
// Redistribution and use in source and binary forms, with or without
// modification, are permitted provided that the following conditions are met:
//
// 1. Redistributions of source code must retain the above copyright notice,
// this list of conditions and the following disclaimer.
//
// 2. Redistributions in binary form must reproduce the above copyright
// notice, this list of conditions and the following disclaimer in the
// documentation and/or other materials provided with the distribution.
//
// 3. Neither the name of the copyright holder nor the names of its
// contributors may be used to endorse or promote products derived from this
// software without specific prior written permission.
//
// Third party software included in this distribution is subject to the
// additional license terms as defined in the /docs/licenses directory.
//
// THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
// AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
// IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
// ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
// LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
// CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
// SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
// INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
// CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
// ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
// POSSIBILITY OF SUCH DAMAGE.
//
// This is part of revision release_sdk_3_2_0-dd5f40c14b of the AmbiqSuite Development Package.
//
//*****************************************************************************  

#include "am_mcu_apollo.h"
#include "am_bsp.h"
#include "am_util.h"

#define BME680_I2C_ADDR       0x77
#define IOM_MODULE            0
#define IOM_SCL_PIN          5 // AM_BSP_IOM0_SCL
#define IOM_SDA_PIN          6 // AM_BSP_IOM0_SDA
#define BME680_CHIP_ID       0x61 // Expected chip ID for BME680

void *g_pIOMHandle;
void configure_i2c(void)
{
    am_hal_iom_config_t iom_config =
    {
        .eInterfaceMode = AM_HAL_IOM_I2C_MODE,
        .ui32ClockFreq = AM_HAL_IOM_100KHZ,
        .pNBTxnBuf = NULL,
        .ui32NBTxnBufLength = 0,
    };

    // Enable IOM and configure pins
    am_hal_gpio_pinconfig(IOM_SCL_PIN, g_AM_BSP_GPIO_IOM0_SCL);
    am_hal_gpio_pinconfig(IOM_SDA_PIN, g_AM_BSP_GPIO_IOM0_SDA);

    // Enable the IOM in the MCU
    am_hal_iom_initialize(IOM_MODULE, &g_pIOMHandle);
    am_hal_iom_power_ctrl(g_pIOMHandle, AM_HAL_SYSCTRL_WAKE, false);
    am_hal_iom_configure(g_pIOMHandle, &iom_config);
    am_hal_iom_enable(g_pIOMHandle);
}

uint8_t bme680_read_chip_id(void)
{
    uint8_t reg = 0xD0; // Chip ID register
    uint32_t chip_id = 0;

    am_hal_iom_transfer_t xfer = {
        .uPeerInfo.ui32I2CDevAddr = BME680_I2C_ADDR,
        .ui32InstrLen = 1,
        .ui32Instr = reg,
        .eDirection = AM_HAL_IOM_RX,
        .pui32RxBuffer = &chip_id,
        .ui32NumBytes = 1,
        .ui32PauseCondition = 0,
        .ui32StatusSetClr = 0,
        .bContinue = false,
        .ui32PauseCondition = 0,
        .ui32StatusSetClr = 0,
    };

    am_hal_iom_blocking_transfer(g_pIOMHandle, &xfer);

    return chip_id;
}

int main(void)
{
    // Set system clock and low-power init
    am_hal_clkgen_control(AM_HAL_CLKGEN_CONTROL_SYSCLK_MAX, 0);
    am_bsp_low_power_init();

    //
    // Initialize the printf interface for ITM/SWO output.
    //
    am_bsp_itm_printf_enable();

    // Initialize the debug printing interface
    am_util_stdio_terminal_clear();
    am_util_stdio_printf("BME680 Test Begin (SDK 3.2.0)\n");

    configure_i2c();

    uint8_t chip_id = bme680_read_chip_id();
    am_util_stdio_printf("BME680 Chip ID: 0x%02X\n", chip_id);

    while (1)
    {
        am_util_delay_us(1000000);
    }
}
