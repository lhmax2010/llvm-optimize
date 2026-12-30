#include "mixed.hpp"
void cross(Containers& c) {
    for (int i=63;i<763;++i) {
        c.vector.push_back(i);
        c.string.push_back('b');
        c.unordered.emplace(i,i+1);
        c.map.emplace(i,i+2);
    }
}
