#include <ext/memory>
int main(){int v[3]{}; __gnu_cxx::temporary_buffer<int*> b(v,v+3); return b.requested_size()!=3;}
