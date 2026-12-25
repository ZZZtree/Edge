#include <array>
#include <cstdint>

// Compute the same row/column counts as adaptive.marker in one RGB read.
// Preserve the thresholds including the reference's floating-point rounding.
extern "C" int marker_counts(const uint8_t* rgb, int* sum_y, int* last_x) {
  static const auto lut=[] {
    std::array<std::array<int,256>,2> a{};
    for(int i=0;i<256;i++) {
      a[0][i]=int(2.7*i);
      a[1][i]=int(1.4*i);
    }
    return a;
  }();
  int cols[800]={}, nx=0, ny=0;
  *sum_y=0;
  *last_x=0;
  for(int y=0;y<540;y++) {
    int count=0;
    for(int x=0;x<800;x++,rgb+=3) {
      if(rgb[0]>110 && rgb[2]<60 && rgb[0]>lut[0][rgb[1]] && rgb[1]>lut[1][rgb[2]]) {
        ++cols[x];
        ++count;
      }
    }
    if(count>20){*sum_y+=y; ++ny;}
  }
  for(int x=0;x<800;x++) if(cols[x]>20){*last_x=x; ++nx;}
  return nx<65 || ny<70 ? 0 : ny;
}
