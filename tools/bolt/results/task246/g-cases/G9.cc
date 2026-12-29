#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
#include <unordered_set>
[[deprecated]] void retired() {}
int main(){ retired(); }
#pragma GCC diagnostic pop
