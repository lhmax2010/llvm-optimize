#include <vector>
#include <string>
#include <deque>
#include <map>
#include <unordered_map>
#include <unordered_set>
#include <cassert>
#include <cstdio>
using V=std::vector<int>;
using B=std::vector<bool>;
using D=std::deque<int>;
using S=std::string;
using M=std::map<int,int>;
using U=std::unordered_map<int,int>;
using H=std::unordered_set<int>;
template<class T> void shape(){std::printf("%zu/%zu ",sizeof(T),alignof(T));}
void update(V& v, B& b, D& d, S& s, M& m, U& u, H& h)
#ifdef PROVIDER
{
  shape<V>();shape<B>();shape<D>();shape<S>();shape<M>();shape<U>();shape<H>();
  std::puts("");
  v.push_back(23);b.push_back(true);d.push_front(42);
  s+="xyz";m[3]=5;u[4]=6;h.insert(8);
}
#else
;
int main() {
  shape<V>();shape<B>();shape<D>();shape<S>();shape<M>();shape<U>();shape<H>();
  std::puts("");
  V v;B b;D d;S s(55,'z');M m;U u;H h;
  update(v,b,d,s,m,u,h);
  assert(v.back()==23 && b.back() && d.front()==42 && s.size()==58);
  assert(m.at(3)==5 && u.at(4)==6 && h.count(8)==1);
}
#endif
