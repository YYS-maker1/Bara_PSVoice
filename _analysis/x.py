import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
cnt = struct.unpack("<I", B[:4])[0]
print("鎸囦护鏁?=", cnt, " 浠ｇ爜瀛楄妭 =", cnt*12, " 缁撴潫鍋忕Щ =", 4+cnt*12)
print("甯搁噺姹?灏鹃儴璧风偣搴斾负 0x%X" % (4+cnt*12))
body = B[4:4+cnt*12]
INS = [struct.unpack("<3I", body[i*12:(i+1)*12]) for i in range(cnt)]
ops = collections.Counter(op for op, a, b in INS)
print("op 鍒嗗竷:", ops.most_common(30))
print()
for op in sorted(ops):
    ar = [a for o, a, b in INS if o == op]
    br = [b for o, a, b in INS if o == op]
    print(f"op {op:2d} n={len(ar):6d}  a: min={min(ar):>8} max={max(ar):>8} 涓嶅悓={len(set(ar)):>5} | "
          f"b: min={min(br):>6} max={max(br):>8} 涓嶅悓={len(set(br)):>5}")

