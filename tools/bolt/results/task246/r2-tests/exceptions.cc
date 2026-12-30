// Count live objects during failed growth and successful self-reference.
#include <vector>
#include <cassert>
#include <cstdio>
#include <stdexcept>

struct counted {
  static inline int live=0, budget=-1;
  int value;
  explicit counted(int n) : value(n) { ++live; }
  counted(const counted& x) : value(x.value) {
    if (budget==0) throw std::runtime_error("copy");
    if (budget>0) --budget;
    ++live;
  }
  counted(counted&& x) noexcept(false) : counted(static_cast<const counted&>(x)) {}
  counted& operator=(const counted& x) { value=x.value; return *this; }
  ~counted(){ --live; }
};
int main() {
  for (int limit=0;limit<6;++limit) {
    {
      counted::budget=-1;
      std::vector<counted> v;
      v.reserve(3);
      v.emplace_back(1);
      while(v.size()<v.capacity()) v.emplace_back(2);
      auto n=v.size();
      counted::budget=limit;
      try {
        v.emplace_back(v.front());
        assert(v.size()==n+1 && v.back().value==1);
      } catch (const std::runtime_error&) {
        assert(v.size()==n && v.front().value==1 && v.back().value==2);
      }
      assert(counted::live==int(v.size()));
    }
    assert(counted::live==0);
  }
  std::puts("exceptions ok");
}
