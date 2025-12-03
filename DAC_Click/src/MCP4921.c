#include "am_mcu_apollo.h"
#include "am_bsp.h"
#include "am_util.h"
#include "DAC_Click_Example.h"
#include "MCP4921.h"

uint32_t wrkb = 0;

// === CONFIGURATION ===
#define MCP4921_IOM_MODULE 0 // IOM instance (0–5)

#define MCP4921_SPI_FREQ AM_HAL_IOM_1MHZ // SPI clock speed

#define MCP4921_CMD_DEFAULT 0x3000 // Buffered, gain = 1, active

void *g_pIOMHandle;

// === INIT FUNCTION ===
void mcp4921_init(void)
{
    uint32_t ui32IomStatus;
    
    am_hal_iom_config_t iomConfig = {
        .eInterfaceMode = AM_HAL_IOM_SPI_MODE,
        .ui32ClockFreq = MCP4921_SPI_FREQ,
        .eSpiMode = AM_HAL_IOM_SPI_MODE_0,
        .pNBTxnBuf = NULL,
        .ui32NBTxnBufLength = 0};

    ui32IomStatus = am_hal_iom_initialize(MCP4921_IOM_MODULE, &g_pIOMHandle);
    if (ui32IomStatus != AM_HAL_STATUS_SUCCESS)
    {
        while(1) // Loop forever on error
        {
            am_util_delay_ms(100);
        }
    }
    ui32IomStatus = am_hal_iom_power_ctrl(g_pIOMHandle, AM_HAL_SYSCTRL_WAKE, false);
    if (ui32IomStatus != AM_HAL_STATUS_SUCCESS)
    {
        while(1) // Loop forever on error
        {
            am_util_delay_ms(100);
        }
    }    
    ui32IomStatus = am_hal_iom_configure(g_pIOMHandle, &iomConfig);
    if (ui32IomStatus != AM_HAL_STATUS_SUCCESS)
    {
        while(1) // Loop forever on error
        {
            am_util_delay_ms(100);
        }
    } 
    ui32IomStatus = am_hal_iom_enable(g_pIOMHandle);
    if (ui32IomStatus != AM_HAL_STATUS_SUCCESS)
    {
        while(1) // Loop forever on error
        {
            am_util_delay_ms(100);
        }
    }
    // Configure chip select pin as GPIO output high (inactive)
    am_hal_gpio_pinconfig(MCP4921_CS_PIN, g_AM_HAL_GPIO_OUTPUT);
    am_hal_gpio_state_write(MCP4921_CS_PIN, AM_HAL_GPIO_OUTPUT_SET);


}

// === WRITE FUNCTION ===
int8_t mcp4921_write(uint16_t dac_value)
{
    uint16_t command = MCP4921_CMD_DEFAULT | (dac_value & 0x0FFF);
    uint8_t tx_buf[2] = {
        (uint8_t)(command >> 8),
        (uint8_t)(command & 0xFF)};
    uint32_t status;


    // Manually control chip select
    am_hal_gpio_state_write(MCP4921_CS_PIN, AM_HAL_GPIO_OUTPUT_CLEAR);

    am_hal_iom_transfer_t xfer = {
        .uPeerInfo.ui32SpiChipSelect = 0, // Not used because we manually control CS
        .ui32InstrLen = 0,
        .ui32Instr = 0,
        .ui32NumBytes = 2,
        .eDirection = AM_HAL_IOM_TX,
        .pui32TxBuffer = (uint32_t *)tx_buf,
        .pui32RxBuffer = (uint32_t *)tx_buf,
        .bContinue = false,
        .ui8RepeatCount = 0,
        .ui8Priority = 0,
        .ui32PauseCondition = false,
        .ui32StatusSetClr = 0};

    status = am_hal_iom_blocking_transfer(g_pIOMHandle, &xfer);
    if (status != AM_HAL_STATUS_SUCCESS)
    {
        return 1;
    }
    am_hal_gpio_state_write(MCP4921_CS_PIN, AM_HAL_GPIO_OUTPUT_SET);

    return 0;
}
