#include <cstddef>
#include <cstdio>
#include <deque>
#include <forward_list>
#include <list>
#include <map>
#include <memory>
#include <queue>
#include <set>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

template<class T> struct CustomAlloc {
    using value_type=T;
    CustomAlloc() = default;
    template<class U> CustomAlloc(const CustomAlloc<U>&) {}
    T* allocate(std::size_t n) { return std::allocator<T>{}.allocate(n); }
    void deallocate(T* p,std::size_t n) { std::allocator<T>{}.deallocate(p,n); }
    template<class U> bool operator==(const CustomAlloc<U>&) const { return true; }
};
struct CustomHash { std::size_t operator()(int n) const { return n; } };
using UMap=std::unordered_map<int,int,CustomHash,std::equal_to<int>,CustomAlloc<std::pair<const int,int>>>;
using UMultiMap=std::unordered_multimap<int,int,CustomHash,std::equal_to<int>,CustomAlloc<std::pair<const int,int>>>;
using USet=std::unordered_set<int,CustomHash,std::equal_to<int>,CustomAlloc<int>>;
using UMultiSet=std::unordered_multiset<int,CustomHash,std::equal_to<int>,CustomAlloc<int>>;
#define TYPES(X) \
 X(vector,std::vector<int>) X(string,std::string) X(deque,std::deque<int>) \
 X(list,std::list<int>) X(forward_list,std::forward_list<int>) X(map,std::map<int,int>) \
 X(set,std::set<int>) X(multimap,std::multimap<int,int>) X(multiset,std::multiset<int>) \
 X(unordered_map,std::unordered_map<int,int>) X(unordered_set,std::unordered_set<int>) \
 X(unordered_multimap,std::unordered_multimap<int,int>) X(unordered_multiset,std::unordered_multiset<int>) \
 X(custom_map,UMap) X(custom_set,USet) X(custom_multimap,UMultiMap) X(custom_multiset,UMultiSet) \
 X(priority_queue,std::priority_queue<int>)
#define DECLARE(name,...) using L_##name=__VA_ARGS__; L_##name object_##name;
TYPES(DECLARE)
int main() {
#define PRINT(name,...) std::printf(#name "\t%zu\t%zu\n",sizeof(L_##name),alignof(L_##name));
 TYPES(PRINT)
}
