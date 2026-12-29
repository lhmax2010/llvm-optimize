#include <cassert>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>

using Key=std::string;
using View=std::string_view;
struct Hash {
    using is_transparent=void;
    std::size_t operator()(View x) const { return std::hash<View>{}(x); }
};
template<class C, class K> void lookup(C& container, const K& key) {
    assert(container.find(key)!=container.end());
    assert(container.count(key)==1);
    auto [lo,hi]=container.equal_range(key);
    assert(lo!=hi && ++lo==hi);
#if __cplusplus >= 202002L
    assert(container.contains(key));
#endif
}

template<class C> void ordered_set() {
    C c;
    c={"a","c"};
    lookup(c,View("a"));
    assert(*c.lower_bound(View("b"))=="c");
    assert(*c.upper_bound(View("a"))=="c");
    c.insert(Key("b"));
#ifdef __cpp_lib_associative_heterogeneous_insertion
    c.insert(View("e"));
    assert(c.count(View("e"))==1);
#endif
#ifdef __cpp_lib_associative_heterogeneous_erasure
    assert(c.erase(View("b"))==1);
#else
    assert(c.erase(Key("b"))==1);
#endif
}
template<class C> void ordered_map() {
    C c;
    c={{"a",1},{"c",3}};
    lookup(c,View("a"));
    assert(c.lower_bound(View("b"))->second==3);
    assert(c.upper_bound(View("a"))->second==3);
    c.insert({Key("b"),2});
#ifdef __cpp_lib_associative_heterogeneous_insertion
    if constexpr (requires { c.try_emplace(View("d"),4); }) {
        c.try_emplace(View("d"),4);
        assert(c.at(View("d"))==4);
    }
#endif
#ifdef __cpp_lib_associative_heterogeneous_erasure
    assert(c.erase(View("b"))==1);
#else
    assert(c.erase(Key("b"))==1);
#endif
}
template<class C> void unordered_set() {
    C c;
    c={"a","c"};
#if __cplusplus >= 202002L
    lookup(c,View("a"));
#else
    lookup(c,Key("a"));
#endif
    c.insert(Key("b"));
#ifdef __cpp_lib_associative_heterogeneous_insertion
    c.insert(View("d"));
    assert(c.count(View("d"))==1);
#endif
#ifdef __cpp_lib_associative_heterogeneous_erasure
    assert(c.erase(View("b"))==1);
#else
    assert(c.erase(Key("b"))==1);
#endif
}
template<class C> void unordered_map() {
    C c;
    c={{"a",1},{"c",3}};
#if __cplusplus >= 202002L
    lookup(c,View("a"));
#else
    lookup(c,Key("a"));
#endif
    c.insert({Key("b"),2});
#ifdef __cpp_lib_associative_heterogeneous_insertion
    if constexpr (requires { c.try_emplace(View("d"),4); }) {
        c.try_emplace(View("d"),4);
        assert(c.at(View("d"))==4);
    }
#endif
#ifdef __cpp_lib_associative_heterogeneous_erasure
    assert(c.erase(View("b"))==1);
#else
    assert(c.erase(Key("b"))==1);
#endif
}
int main() {
    ordered_map<std::map<Key,int,std::less<>>>();
    ordered_map<std::multimap<Key,int,std::less<>>>();
    ordered_set<std::set<Key,std::less<>>>();
    ordered_set<std::multiset<Key,std::less<>>>();
    unordered_map<std::unordered_map<Key,int,Hash,std::equal_to<>>>();
    unordered_map<std::unordered_multimap<Key,int,Hash,std::equal_to<>>>();
    unordered_set<std::unordered_set<Key,Hash,std::equal_to<>>>();
    unordered_set<std::unordered_multiset<Key,Hash,std::equal_to<>>>();
}
