#include <vector>
struct flag { operator bool() && { return true; } };
int main() { std::vector<bool> v; v.emplace_back(flag{}); return !v[0]; }
