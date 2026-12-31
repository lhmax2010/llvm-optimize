// "{}" as third argument: size_type vs the new const allocator_type& overload (LWG 2713)
#include <unordered_map>
#include <unordered_set>
#include <memory_resource>
template<class T> struct Agg { using value_type = T; Agg() = default; template<class U> Agg(const Agg<U>&) {}
  T* allocate(std::size_t n) { return std::allocator<T>().allocate(n); } void deallocate(T* p, std::size_t n) { std::allocator<T>().deallocate(p, n); }
  bool operator==(const Agg&) const { return true; } bool operator!=(const Agg&) const { return false; } };
using P = std::pair<const int, int>; using H = std::hash<int>; using E = std::equal_to<int>;
P a[2]; int b[2];
#if N == 1
std::unordered_map<int,int> m(a, a+2, {});
#elif N == 2
std::unordered_map<int,int> m({{1,1},{2,2}}, {});
#elif N == 3
std::unordered_set<int> m(b, b+2, {});
#elif N == 4
std::unordered_set<int> m({1,2}, {});
#elif N == 5
std::unordered_map<int,int,H,E,std::pmr::polymorphic_allocator<P>> m(a, a+2, 0);
#elif N == 6
std::unordered_map<int,int,H,E,std::pmr::polymorphic_allocator<P>> m(a, a+2, {});
#elif N == 7
std::unordered_map<int,int,H,E,Agg<P>> m(a, a+2, {});
#elif N == 8
std::unordered_map<int,int,H,E,std::pmr::polymorphic_allocator<P>> m({{1,1}}, 0);
#elif N == 9
std::unordered_multimap<int,int> m(a, a+2, {}, {});
#elif N == 10
std::unordered_map<int,int> m(a, a+2, 0, {});
#elif N == 11
std::unordered_map<int,int> m({{1,1}}, 0, {});
#elif N == 12
std::unordered_set<int> m(b, b+2, 0, {});
#endif
int main() {}
