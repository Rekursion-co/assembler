/* STM32G030F6. The last page of 2 KB keeps the table. The first 256 bytes of the memory belong to the values that the test stand reads */
MEMORY
{
  FLASH : ORIGIN = 0x08000000, LENGTH = 30K
  RAM : ORIGIN = 0x20000100, LENGTH = 8K - 256
}
