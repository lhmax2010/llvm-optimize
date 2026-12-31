// Check debug metadata only. Never dereference an invalidated iterator.
#include <vector>
#include <cstdio>
#include <cassert>
int main() {
  std::vector<int> v{1,2,3,4};
  v.reserve(16);
  const auto cap = v.capacity();
  auto before = v.begin(), at = before+2, after = before+3, oldend=v.end();
  int data[] = {8,9};
#ifdef CLASSIC_INSERT
  auto result = v.insert(v.begin()+2, data, data+2);
#else
  auto result = v.insert_range(v.begin()+2, data);
#endif
  assert(cap == v.capacity() && *before == 1 && *result == 8);
  std::printf("insert before=%d at=%d after=%d end=%d\n",
              before._M_singular(),at._M_singular(),after._M_singular(),oldend._M_singular());
  bool wrong=before._M_singular() || !at._M_singular() || !after._M_singular() || !oldend._M_singular();
#ifdef CLASSIC_INSERT
  return wrong;
#else
  auto old = v.end();
  v.append_range(data);
  std::printf("append end=%d\n",old._M_singular());
  return wrong || !old._M_singular();
#endif
}
