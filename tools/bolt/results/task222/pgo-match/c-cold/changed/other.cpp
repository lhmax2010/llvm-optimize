extern volatile int salt;
extern "C" int cold(int x) { return x > salt ? x + 8 : x - 8; }
extern "C" int removed(int x) { return x + 9; }
