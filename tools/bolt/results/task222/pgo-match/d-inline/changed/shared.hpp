extern volatile int salt;
inline __attribute__((noinline)) int shared(int x) { return x > salt ? x + 7 : x - 7; }
