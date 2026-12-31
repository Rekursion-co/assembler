/* STM32G031G8. The last page of 2 KB keeps what the board learned on the bench, the one before it the place when the supply went off. The first 256 bytes of the memory belong to the values that the test stand reads */
MEMORY
{
  FLASH : ORIGIN = 0x08000000, LENGTH = 60K
  RAM : ORIGIN = 0x20000100, LENGTH = 8K - 256
}
