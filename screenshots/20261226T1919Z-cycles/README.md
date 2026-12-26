# Independent material checks in Blender 3.4.1

The eight lossless frames isolate changes to the Cycles checker in 20261226-14. Both versions use the same source models, illumination, view and 96 samples. The previous tool was rerun with the sample count increased from 12. The new checker offers a sample count option. The [frame ledger](frames.csv) records source and image checksums, bytes and subject contrast.

X200 and X210 exercise normalized three-component vertex colours. The decoded temporary glTF now pads the rows to a four-byte stride and uses the extrema of the actual decoded positions. The validator reported no errors on either detail level. Each level still reports two warnings for X200 and three for X210 because those source models rely on the renderer to generate tangents. The checker also preserves externally supplied tangent streams when positions are Draco compressed. Its tests cover offsets, strides, truncation and interleaving.

The Blender 3.4 importer can lose neutral dielectric specular strength and link an unwanted tint. The checker sets the single Principled shader's neutral specular input from the stated strength and normal-incidence Fresnel reflectance. This narrowly scoped correction skips coloured, textured and transmissive specular materials. Importer warnings during tint generation can precede the correction. A separate audit checked the resulting socket values and had no nonfinite pixels in loaded images. This is a normal-incidence calibration only. Blender and the browser can still differ at grazing angles, in tangent generation, tone mapping and texture filtering.

The gallery model files are unchanged. Both products remain under visual review. Private comparison sheets and reference photographs are excluded.
