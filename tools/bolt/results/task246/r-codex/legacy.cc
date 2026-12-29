#include <bits/stdc++.h>
#include <ext/slist>
#include <ext/rope>
#include <cassert>
template<typename T>void sequence(){
 T a(37,'x'),b(a.begin(),a.end());a.assign(4,'y');a.insert(a.begin(),b.begin(),b.end());
 a.insert(a.begin(),3,'z');assert(a.size()==44 && *a.begin()=='z');
 assert(std::count(a.begin(),a.end(),'x')==37);
}
struct Nontriv {
 static int live,n;
 Nontriv(){++live;}
 Nontriv(const Nontriv&){if(!n--)throw 5;++live;}
 ~Nontriv(){--live;}
};
int Nontriv::live=0;int Nontriv::n=0;
int main(){
 sequence<std::vector<char> >();sequence<std::deque<char> >();sequence<std::list<char> >();
 sequence<std::string>();sequence<__gnu_cxx::slist<char> >();
 std::vector<bool>b;b.assign(6,true);b.insert(b.begin(),2,false);assert(!b.front()&&b.size()==8);
 std::map<int,int> a; a[3]=5;std::multimap<int,int> m(a.begin(),a.end());m.insert(a.begin(),a.end());assert(m.count(3)==2);
 std::set<int> s;s.insert(9);std::multiset<int> t(s.begin(),s.end());t.insert(s.begin(),s.end());assert(t.count(9)==2);
 std::allocator<Nontriv> al;Nontriv *p=al.allocate(6);
 { Nontriv item;
 for(int j=0;j<3;++j){
  Nontriv::n=2;
  try{
   if(j==0)std::uninitialized_fill(p,p+6,item);
   else if(j==1)std::uninitialized_fill_n(p,6,item);
   else {Nontriv x[6];std::uninitialized_copy(x,x+6,p);}
   assert(false);
  }catch(int n){assert(n==5&&Nontriv::live==1);}
 }
 }
 al.deallocate(p,6);assert(!Nontriv::live);
}
