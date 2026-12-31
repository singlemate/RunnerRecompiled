// Android arm64 smoke test for the packaged D3D9 library, no game required.
// Use the DXVK native headers. Run with the library path as argv[1].
#include <d3d9.h>
#include <media/NdkImageReader.h>
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <unistd.h>

#define CHECK(op) do { auto hr = (op); if (hr != 0) { fprintf(stderr, "%s: %#x\n", #op, unsigned(hr)); return 1; } } while (0)

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  setbuf(stdout, nullptr);
  auto media = dlopen("libmediandk.so", RTLD_NOW);
  auto lib = dlopen(argv[1], RTLD_NOW);
  if (!lib || !media) { fprintf(stderr, "%s\n", dlerror()); return 3; }
  auto makeReader = reinterpret_cast<decltype(&AImageReader_new)>(dlsym(media, "AImageReader_new"));
  auto getWindow = reinterpret_cast<decltype(&AImageReader_getWindow)>(dlsym(media, "AImageReader_getWindow"));
  auto setWindow = reinterpret_cast<void(*)(ANativeWindow*)>(dlsym(lib, "dxvk_android_set_window"));
  auto create = reinterpret_cast<IDirect3D9*(*)(UINT)>(dlsym(lib, "Direct3DCreate9"));
  if (!makeReader || !getWindow || !setWindow || !create) return 4;
  AImageReader *reader = nullptr;
  ANativeWindow *window = nullptr;
  CHECK(makeReader(320, 180, AIMAGE_FORMAT_RGBA_8888, 3, &reader));
  CHECK(getWindow(reader, &window));
  setWindow(window);
  auto api = create(D3D_SDK_VERSION);
  if (!api || !api->GetAdapterCount()) return 5;
  D3DCAPS9 caps = {};
  CHECK(api->GetDeviceCaps(0, D3DDEVTYPE_HAL, &caps));
  printf("MaxUserClipPlanes=%u\n", unsigned(caps.MaxUserClipPlanes));
  D3DPRESENT_PARAMETERS pp = {};
  pp.BackBufferWidth = 320;
  pp.BackBufferHeight = 180;
  pp.BackBufferFormat = D3DFMT_X8R8G8B8;
  pp.BackBufferCount = 1;
  pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
  pp.Windowed = TRUE;
  pp.hDeviceWindow = reinterpret_cast<HWND>(window);
  IDirect3DDevice9 *dev = nullptr;
  CHECK(api->CreateDevice(0, D3DDEVTYPE_HAL, pp.hDeviceWindow,
    D3DCREATE_HARDWARE_VERTEXPROCESSING | D3DCREATE_MULTITHREADED, &pp, &dev));
  puts("CreateDevice OK");
  auto render = [&](bool sm3) -> int {
    CHECK(dev->Clear(0, nullptr, D3DCLEAR_TARGET, 0xff0000ff, 1, 0));
    CHECK(dev->BeginScene());
    CHECK(dev->SetRenderState(D3DRS_LIGHTING, FALSE));
    CHECK(dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE));
    CHECK(dev->SetFVF((sm3 ? D3DFVF_XYZ : D3DFVF_XYZRHW) | D3DFVF_DIFFUSE));
    struct Vertex { float x,y,z,w; unsigned color; };
    Vertex tri[] = {{10,10,0,1,0xffff0000}, {310,10,0,1,0xffff0000}, {160,170,0,1,0xffff0000}};
    if (sm3) {
      // VS 3.0 passthrough of position and diffuse colour. PS 3.0 outputs colour.
      const DWORD vs[] = {
        D3DVS_VERSION(3,0),
        0x0200001f, 0x80000000, 0x900f0000, // dcl_position v0
        0x0200001f, 0x8000000a, 0x900f0001, // dcl_color v1
        0x0200001f, 0x80000000, 0xe00f0000, // dcl_position o0
        0x0200001f, 0x8000000a, 0xe00f0001, // dcl_color o1
        0x02000001, 0xe00f0000, 0x90e40000, // mov o0, v0
        0x02000001, 0xe00f0001, 0x90e40001, // mov o1, v1
        0xffff
      };
      const DWORD ps[] = {
        D3DPS_VERSION(3,0),
        0x0200001f, 0x8000000a, 0x900f0000,
        0x02000001, 0x800f0800, 0x90e40000, // mov oC0, v0
        0xffff
      };
      IDirect3DVertexShader9 *v = nullptr;
      IDirect3DPixelShader9 *p = nullptr;
      CHECK(dev->CreateVertexShader(vs, &v));
      CHECK(dev->CreatePixelShader(ps, &p));
      CHECK(dev->SetVertexShader(v));
      CHECK(dev->SetPixelShader(p));
      v->Release();
      p->Release();
      struct Point { float x,y,z; unsigned color; };
      Point points[] = {{-.9f,.9f,.5f,0xff00ff00}, {.9f,.9f,.5f,0xff00ff00}, {0,-.9f,.5f,0xff00ff00}};
      CHECK(dev->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, points, sizeof(Point)));
    } else {
      CHECK(dev->DrawPrimitiveUP(D3DPT_TRIANGLELIST, 1, tri, sizeof(Vertex)));
    }
    CHECK(dev->EndScene());
    IDirect3DSurface9 *rt = nullptr, *copy = nullptr;
    CHECK(dev->GetRenderTarget(0, &rt));
    CHECK(dev->CreateOffscreenPlainSurface(320,180,D3DFMT_X8R8G8B8,D3DPOOL_SYSTEMMEM,&copy,nullptr));
    CHECK(dev->GetRenderTargetData(rt, copy));
    D3DLOCKED_RECT rect = {};
    CHECK(copy->LockRect(&rect, nullptr, D3DLOCK_READONLY));
    auto row = reinterpret_cast<unsigned*>(static_cast<char*>(rect.pBits) + 90 * rect.Pitch);
    unsigned center = row[160] & 0xffffff, edge = row[2] & 0xffffff;
    printf("center=%06x edge=%06x\n",center,edge);
    CHECK(copy->UnlockRect());
    CHECK(dev->Present(nullptr,nullptr,nullptr,nullptr));
    copy->Release();
    rt->Release();
    return center == (sm3 ? 0x00ff00u : 0xff0000u) && edge == 0x0000ff ? 0 : 6;
  };
  CHECK(render(false));
  CHECK(render(true));
  dev->Release();
  api->Release();
  setWindow(nullptr);
  return 0;
}
