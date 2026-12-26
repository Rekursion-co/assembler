/* STM32G070CB. The last page of 2 KB keeps the setup. The first 256 bytes of the memory belong to the values that the test stand reads */
MEMORY
{
  FLASH : ORIGIN = 0x08000000, LENGTH = 126K
  RAM : ORIGIN = 0x20000100, LENGTH = 36K - 256
}
