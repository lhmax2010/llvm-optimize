#include "../shared.hpp"
static __attribute__((noinline)) int twin(int x) { return x > salt ? x + 2 : x - 2; }
extern "C" __attribute__((noinline)) int hot(int x) { return x + 6; }
extern "C" int left(int x) { return shared(x) + hot(x) + twin(x); }
