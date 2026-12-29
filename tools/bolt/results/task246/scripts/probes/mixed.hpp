#include <map>
#include <string>
#include <unordered_map>
#include <vector>
struct Containers {
    std::vector<int> vector;
    std::string string;
    std::unordered_map<int,int> unordered;
    std::map<int,int> map;
};
void cross(Containers&);
