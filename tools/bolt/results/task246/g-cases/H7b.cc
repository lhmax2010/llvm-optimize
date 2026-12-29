#include <algorithm>
int main(){int v[4]{}; std::stable_partition(v,v+4,[](int x){return x>0;});}
