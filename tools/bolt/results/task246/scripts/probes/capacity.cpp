#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <vector>
#ifdef CHECK_ALLOC
template<class T> struct Alloc {
    using value_type=T;
    static inline T* addresses[128]{};
    static inline std::size_t sizes[128]{};
    static inline unsigned uses=0,calls=0,expanded=0,releases=0,bad=0;
    T* remember(std::size_t n) {
        auto* p=std::allocator<T>{}.allocate(n);
        if (uses==128) std::abort();
        addresses[uses]=p;
        sizes[uses++]=n;
        return p;
    }
    T* allocate(std::size_t n) { return remember(n); }
    std::allocation_result<T*> allocate_at_least(std::size_t n) {
        ++calls;
        ++expanded;
        return {remember(n+3),n+3};
    }
    void deallocate(T* p,std::size_t n) {
        ++releases;
        for (unsigned i=0;i<uses;++i) if (addresses[i]==p) {
            bad += sizes[i]!=n;
            addresses[i]=nullptr;
            std::allocator<T>{}.deallocate(p,sizes[i]);
            return;
        }
        std::abort();
    }
    bool operator==(const Alloc&) const { return true; }
};
#endif
template<class C> void capacity(const char* name) {
    C c;
    auto old=c.capacity();
    std::printf("%s %zu",name,old);
    for (int i=0;i<2048;++i) {
        c.push_back('a');
        if (old!=c.capacity()) {
            old=c.capacity();
            std::printf(" %zu",old);
        }
    }
    std::puts("");
}
int main() {
    capacity<std::vector<char>>("vector");
    capacity<std::string>("string");
#ifdef CHECK_ALLOC
    capacity<std::vector<char,Alloc<char>>>("custom-vector");
    capacity<std::basic_string<char,std::char_traits<char>,Alloc<char>>>("custom-string");
    std::printf("custom allocator allocate_at_least=%u expanded=%u deallocations=%u mismatches=%u\n",
        Alloc<char>::calls,Alloc<char>::expanded,Alloc<char>::releases,Alloc<char>::bad);
    return Alloc<char>::calls==0 || Alloc<char>::bad!=0;
#endif
}
