/* STM32G474VE. The first 256 bytes of the memory belong to the values that the test stand reads */
MEMORY
{
  FLASH : ORIGIN = 0x08000000, LENGTH = 512K
  RAM : ORIGIN = 0x20000100, LENGTH = 96K - 256
}
