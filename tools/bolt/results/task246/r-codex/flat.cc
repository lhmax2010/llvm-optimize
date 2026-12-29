#include <flat_map>
#include <memory>
#include <cassert>
#include <ranges>
#include <cstdio>
struct C{
 int x; static inline int moves=0;
 C(int n):x(n){} C(const C&)=default; C(C&&o)noexcept:x(o.x){++moves;}
 C&operator=(const C&)=default;C&operator=(C&&o)noexcept{x=o.x;++moves;return *this;}
 auto operator<=>(const C&) const = default;
};
int main(){
#ifdef MOVEONLY
 std::pair<int,std::unique_ptr<int>> pairs[]={{2,std::make_unique<int>(2)},{1,std::make_unique<int>(1)}};
 std::flat_map<int,std::unique_ptr<int>> m;
 m.insert_range(std::views::as_rvalue(pairs));assert(m.size()==2&&*m[1]==1&&*m[2]==2);
#else
 std::pair<C,C> pairs[]={{1,1},{2,2},{3,3}};
#ifdef RESERVE
 std::vector<C> k,v;k.reserve(3);v.reserve(3);std::flat_map<C,C> m(std::sorted_unique,std::move(k),std::move(v));
#else
 std::flat_map<C,C> m;
#endif
 C::moves=0;
 m.insert(std::sorted_unique,std::make_move_iterator(pairs),std::make_move_iterator(pairs+3));
 printf("moves=%d size=%zu\n",C::moves,m.size());
 assert(m.size()==3);
#endif
}
