#include <memory>
#include <deque>
#include <vector>
#include <algorithm>
#include <cassert>
#include <ext/rope>
struct It:std::iterator<std::forward_iterator_tag,char>{
 char *p;It(char*q=0):p(q){} char&operator*()const{return *p;}
 It& operator++(){++p;return *this;} It operator++(int){It t(*this);++*this;return t;}
 bool operator==(It t)const{return p==t.p;}bool operator!=(It t)const{return p!=t.p;}
};
template<class C>void verify(const C&c,int n){assert((int)c.size()==n&&std::count(c.begin(),c.end(),'a')==n);}
int main(){
 std::allocator<char>a;char*p=a.allocate(60);
 std::uninitialized_fill(It(p),It(p+10),'a');
 assert(std::uninitialized_fill_n(It(p+10),10,'a')==It(p+20));
 std::uninitialized_fill(p+20,p+30,'a');
 assert(std::uninitialized_fill_n(p+30,10,'a')==p+40);
 typedef __gnu_cxx::__normal_iterator<char*,std::vector<char> > N;
 std::uninitialized_fill(N(p+40),N(p+50),'a');
 assert(std::uninitialized_fill_n(N(p+50),10,'a')==N(p+60));
 assert(std::count(p,p+60,'a')==60);a.deallocate(p,60);
 std::deque<char>d(1025,'a');verify(d,1025);
 d.resize(2050,'a');verify(d,2050);
 d.insert(d.begin(),518,'a');verify(d,2568);
 d.insert(d.begin()+3,8,'a');verify(d,2576);
 d.insert(d.end()-3,8,'a');verify(d,2584);
 d.assign(4800,'a');verify(d,4800);
 std::vector<char>v(8,'a');v.resize(20,'a');v.reserve(200);
 v.insert(v.end()-1,14,'a');v.assign(80,'a');verify(v,80);
 v.insert(v.begin()+2,512,'a');verify(v,592);
 __gnu_cxx::crope str(600,'a');assert(str.size()==600&&str[599]=='a');
}
