extern volatile int salt;
extern "C" int cold(int x) { return x + 8; }
extern "C" int new_function(int x) { return x + 9; }
