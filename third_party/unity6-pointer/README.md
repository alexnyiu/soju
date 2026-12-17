# Unity 6 pointer support

MIT, Furkan Doğan. Unmodified source and license from
https://github.com/FurkanDGN/unity6-wine-pointer-fix/tree/a35847196330fb2e2ef651244047c8d961b0147d

Rebuild from the repository root with LLVM-MinGW 20261215 (UCRT).
Update the allowed digest in scripts/unity6_pointer.py after reviewing changes.

    x86_64-w64-mingw32-gcc -shared -O2 -Wl,--no-insert-timestamp -s -o third_party/unity6-pointer/version.dll third_party/unity6-pointer/version_ptrfix.c third_party/unity6-pointer/version.def -luser32

Wine 11.0 lacks mouse-to-pointer translation. The Steam game sheet offers
the fix for x64 Unity 6 players in the standard bottle. The DLL is local to
the game. Wine scopes its override by executable filename within the bottle.
