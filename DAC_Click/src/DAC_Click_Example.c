#include "am_mcu_apollo.h"
#include "am_bsp.h"
#include "am_util.h"
#include "MCP4921.h"
#include "DAC_Click_Example.h"

uint32_t wrka = 0;

// // GPIO Interrupt Service Routine
// void am_gpio_isr(void)
// {

//     //
//     // Delay for debounce.
//     //
//     am_util_delay_ms(200);

//     //
//     // Clear the GPIO Interrupt (write to clear).
//     //
//     AM_HAL_GPIO_MASKCREATE(GpioIntMask);
//     am_hal_gpio_interrupt_clear(AM_HAL_GPIO_MASKBIT(pGpioIntMask, AM_BSP_GPIO_BUTTON0));

//     if (AM_HAL_GPIO_MASKBIT(pGpioIntMask, AM_BSP_GPIO_BUTTON0))
//     {
//         am_hal_gpio_state_write(LED_PIN, AM_HAL_GPIO_OUTPUT_TOGGLE);
//     }
// }


int main(void)
{
    // Disable global interrupts during initialization
    am_hal_interrupt_master_disable();

    // Configure LED pin as output
    // am_hal_gpio_pinconfig(LED_PIN, g_AM_HAL_GPIO_OUTPUT);
    // am_hal_gpio_state_write(LED_PIN, AM_HAL_GPIO_OUTPUT_CLEAR);
    am_hal_gpio_pinconfig(AM_BSP_GPIO_LED1, g_AM_HAL_GPIO_OUTPUT);
    am_hal_gpio_state_write(AM_BSP_GPIO_LED1, AM_HAL_GPIO_OUTPUT_CLEAR);

    // // Configure button pin as input with internal pull-up
    // am_hal_gpio_pinconfig(BUTTON_PIN, g_AM_HAL_GPIO_INPUT_PULLUP);

    // Configure IOM0 SCK on GPIO5
    am_hal_gpio_pinconfig(5, g_AM_BSP_GPIO_IOM0_SCK);
    // Configure IOM0 MIS0 on GPIO6
    am_hal_gpio_pinconfig(6, g_AM_BSP_GPIO_IOM0_MISO);
    // Configure IOM0 MOSI on GPIO7
    am_hal_gpio_pinconfig(7, g_AM_BSP_GPIO_IOM0_MOSI);

    // Configure CS as a GPIO output
    am_hal_gpio_pinconfig(MCP4921_CS_PIN, g_AM_HAL_GPIO_OUTPUT);     // CS pin
    am_hal_gpio_state_write(MCP4921_CS_PIN, AM_HAL_GPIO_OUTPUT_SET); // Set CS high (inactive)

    //
    // Initialize the MCP4921 DAC driver.
    //
    mcp4921_init();

    // //
    // // Clear the GPIO Interrupt (write to clear).
    // //
    // AM_HAL_GPIO_MASKCREATE(GpioIntMask);
    // am_hal_gpio_interrupt_clear(AM_HAL_GPIO_MASKBIT(pGpioIntMask, AM_BSP_GPIO_BUTTON0));

    // //
    // // Enable the GPIO/button interrupt.
    // //
    // am_hal_gpio_interrupt_enable(AM_HAL_GPIO_MASKBIT(pGpioIntMask, AM_BSP_GPIO_BUTTON0));

    // // Enable GPIO interrupt in the NVIC
    // NVIC_EnableIRQ(GPIO_IRQn);

    // // Enable global interrupts
    // am_hal_interrupt_master_enable();

    // Main loop: enter deep sleep until interrupt
    while (1)
    {
        am_hal_gpio_state_write(AM_BSP_GPIO_LED1, AM_HAL_GPIO_OUTPUT_TOGGLE);

        mcp4921_write(2481); // Send 2.0 value
        am_util_delay_ms(10);

        am_util_delay_ms(100);
    }
}