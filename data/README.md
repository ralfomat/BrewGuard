# Pico Data Files

Keep local copies of `users.txt` and `brew_time.txt` here. Git ignores both files.
For initial setup, create them as needed and copy them to the root of the Pico.

- `users.txt` contains one CSV record per line: the decimal RFID tag ID, the
  brew count, and the role (`admin` or `user`). Set the initial count to `0`.
- `brew_time.txt` contains the brew duration in seconds as a single integer
  from 1 to 255. The firmware defaults to 30 seconds if the file is absent.
