// 0004/0022: calls accepted before the LWG 2713 overloads must still be accepted
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <memory_resource>
template<class C, class V> void t() { std::vector<V> v(2); auto b = v.begin(), e = v.end(); using A = typename C::allocator_type; using H = typename C::hasher; A a;
 C c1(b, e); C c2(b, e, {}); C c3(b, e, 0); C c4(b, e, 7u); C c6(b, e, 0, H()); C c7(b, e, 0, a); C c8(b, e, 0, H(), a); C c9(b, e, a);
 std::initializer_list<V> l{V(), V()}; C d1(l); C d3(l, 0); C d4(l, 3, a); C d5(l, a); C d6(l, 0, H(), a); C d7{V(), V()}; C d9({V()}, a); C f1(0, a), f2(a), f3(c1, a), f4(std::move(c1), a); }
template<class T> using pa = std::pmr::polymorphic_allocator<T>;
int main() { using P = std::pair<const int, int>; using H = std::hash<int>; using E = std::equal_to<int>;
 t<std::unordered_map<int,int>, P>(); t<std::unordered_multimap<int,int>, P>(); t<std::unordered_set<int>, int>(); t<std::unordered_multiset<int>, int>();
 t<std::unordered_map<int,int,H,E,pa<P>>, P>(); t<std::unordered_multimap<int,int,H,E,pa<P>>, P>(); t<std::unordered_set<int,H,E,pa<int>>, int>(); t<std::unordered_multiset<int,H,E,pa<int>>, int>();
 std::pmr::monotonic_buffer_resource r; int x[] = {1,2}; std::pmr::unordered_set<int> s(x, x+2, &r); if (s.get_allocator().resource() != &r) __builtin_abort(); }
