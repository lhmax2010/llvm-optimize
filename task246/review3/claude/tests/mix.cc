#include <deque>
#include <vector>
#include <cstdio>
typedef std::vector<int> V;
#ifdef OTHER
void other(std::deque<V>& d) { const V e[1] = {}; d.insert(d.begin() + 1, e, e); }
#else
void other(std::deque<V>&);
int main() { std::deque<V> d{{1}, {2, 3}, {4}, {5, 6}, {7}}; const auto s = d; const V e[1] = {}; d.insert(d.begin() + 1, e, e); std::puts(d == s ? "ok" : "CORRUPTED"); return 0; (void)&other; }
#endif
