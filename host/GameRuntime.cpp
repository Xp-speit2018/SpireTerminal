#include <windows.h>
#include <string>
#include <vector>
#include <cstdio>
using namespace std;
string utf8(wstring w){
 int n=WideCharToMultiByte(CP_UTF8,0,w.c_str(),-1,nullptr,0,nullptr,nullptr);
 string s(n,0);WideCharToMultiByte(CP_UTF8,0,w.c_str(),-1,&s[0],n,nullptr,nullptr);
 s.pop_back();return s;
}
int wmain(int argc,wchar_t** argv){
 if(argc<3)return 2;
 wstring dir=argv[1],app=argv[2];
 auto parent=app.substr(0,app.find_last_of(L"\\/"));
 SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
 AddDllDirectory(dir.c_str());
 auto lib=LoadLibraryExW((dir+L"\\coreclr.dll").c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
 if(!lib)return 3;
 using Init=int(__stdcall *)(const char*,const char*,int,const char**,const char**,void**,unsigned*);
 using Run=int(__stdcall *)(void*,unsigned,int,const char**,const char*,unsigned*);
 using Stop=int(__stdcall *)(void*,unsigned);
 auto init=(Init)GetProcAddress(lib,"coreclr_initialize");
 auto run=(Run)GetProcAddress(lib,"coreclr_execute_assembly");
 auto stop=(Stop)GetProcAddress(lib,"coreclr_shutdown");
 if(!init||!run||!stop)return 4;
 string tpa;
 for(auto path:{dir,parent}){
  WIN32_FIND_DATAW f;
  HANDLE h=FindFirstFileW((path+L"\\*.dll").c_str(),&f);
  if(h==INVALID_HANDLE_VALUE)return 5;
  do{
   wstring name=f.cFileName;
   if(path==dir && name.find(L"System.")!=0 && name.find(L"Microsoft.")!=0 && name!=L"mscorlib.dll" && name!=L"netstandard.dll" && name!=L"WindowsBase.dll")continue;
   tpa+=utf8(path+L"\\"+name)+";";
  }while(FindNextFileW(h,&f));
  FindClose(h);
 }
 string base=utf8(parent+L"\\"),native=utf8(dir)+";"+base,assembly=utf8(app);
 wchar_t path[32768];GetModuleFileNameW(nullptr,path,32768);
 const char* keys[]={"TRUSTED_PLATFORM_ASSEMBLIES","APP_CONTEXT_BASE_DIRECTORY","NATIVE_DLL_SEARCH_DIRECTORIES","System.Runtime.TieredCompilation","System.GC.Concurrent"};
 const char* values[]={tpa.c_str(),base.c_str(),native.c_str(),"true","false"};
 void* host=nullptr;unsigned domain=0,exitCode=1;
 int hr=init(utf8(path).c_str(),"SpireHost",5,keys,values,&host,&domain);
 if(hr<0){fprintf(stderr,"init %x\n",hr);return 6;}
 vector<string> args;vector<const char*> ptr;
 for(int i=3;i<argc;i++)args.push_back(utf8(argv[i]));
 for(auto& a:args)ptr.push_back(a.c_str());
 hr=run(host,domain,(int)ptr.size(),ptr.data(),assembly.c_str(),&exitCode);
 stop(host,domain);
 if(hr<0){fprintf(stderr,"run %x\n",hr);return 7;}
 return exitCode;
}
