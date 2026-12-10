#include "../shared.hpp"
static __attribute__((noinline)) int twin(int x) { return x + 3; }
extern "C" int right(int x) { return shared(x) + twin(x); }
