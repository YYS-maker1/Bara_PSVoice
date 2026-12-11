import io

p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
t = io.open(p, encoding="utf-8", newline="").read()

old = "    if (viaChannel) {"
new = """    if (viaChannel == 2) {
        /* the engine's own channel path: put the id into the channel slot and
           let PlayChannel pick it up, so the game registers "this line has a
           voice" (back log note button included) */
        void *obj = (void *)(INT_PTR)g_gameObj;
        char *slot;
        int ch = 7;

        if (!obj) {
            QLog("NATIVE-NOTHIS", 2, copy);
            return;
        }
        if (ch >= CHAN_MAX) ch = CHAN_MAX - 1;
        slot = (char *)obj + OFF_CHANID + (SIZE_T)ch * CHANID_STRIDE;
        lstrcpynA(slot, copy, CHANID_STRIDE);
        QLog("NATIVE-PC", ch, copy);
        CallPC(obj, ch);
        return;
    }

    if (viaChannel) {"""

assert t.count(old) == 1, t.count(old)
t = t.replace(old, new, 1)
io.open(p, "w", encoding="utf-8", newline="").write(t)
print("patched")
