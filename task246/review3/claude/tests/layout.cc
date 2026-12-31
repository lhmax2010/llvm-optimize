#include <vector>
#include <deque>
#include <string>
#include <list>
#include <forward_list>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
#include <cstdio>
#define P(...) std::printf("%zu/%zu ", sizeof(__VA_ARGS__), alignof(__VA_ARGS__))
struct D : std::vector<bool> { char c; }; struct E : std::unordered_map<int,int> { char c; }; struct F : std::string { char c; }; struct G : std::deque<int> { char c; };
int main() { P(std::vector<int>); P(std::vector<bool>); P(std::deque<int>); P(std::string); P(std::wstring); P(std::list<int>); P(std::forward_list<int>); P(std::map<int,int>); P(std::set<int>);
 P(std::unordered_map<int,int>); P(std::unordered_multimap<int,int>); P(std::unordered_set<int>); P(std::unordered_multiset<int>); P(std::unordered_map<std::string,int>::iterator); P(std::unordered_set<int>::node_type); P(D); P(E); P(F); P(G); std::puts(""); }
