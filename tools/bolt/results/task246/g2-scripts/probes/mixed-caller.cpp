#include "mixed.hpp"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>

struct Record { void* ptr; std::size_t size; };
static Record allocations[65536];
static unsigned live=0, sized=0, mismatch=0;
void* operator new(std::size_t bytes) {
    void* p=std::malloc(bytes ? bytes : 1);
    if (!p) throw std::bad_alloc();
    if (live==65536) std::abort();
    allocations[live++]={p,bytes};
    return p;
}
static void dispose(void* p,std::size_t bytes,bool check) {
    if (!p) return;
    for (unsigned i=0;i<live;++i) if (allocations[i].ptr==p) {
        if (check) { ++sized; mismatch+=(bytes!=allocations[i].size); }
        allocations[i]=allocations[--live];
        std::free(p);
        return;
    }
    std::abort();
}
void operator delete(void* p) noexcept { dispose(p,0,false); }
void operator delete(void* p,std::size_t bytes) noexcept { dispose(p,bytes,true); }
int main() {
    {
        Containers c;
        for (int i=0;i<63;++i) {
            c.vector.push_back(i);
            c.string.push_back('a');
            c.unordered.emplace(i,i);
            c.map.emplace(i,i);
        }
        cross(c);
        assert(c.vector.size()==763 && c.string.size()==763 && c.string.back()=='b');
        assert(c.unordered.at(100)==101 && c.map.at(100)==102);
        c.vector.push_back(90);
        c.string.push_back('c');
        c.unordered.erase(100);
        c.map.erase(100);
    }
    std::printf("sized_release=%u size_mismatch=%u live=%u\n",sized,mismatch,live);
    return sized==0 || mismatch!=0 || live!=0;
}
