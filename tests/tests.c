/************************************************************************/
/*      TESTS: the BIOS and BDOS of CP/M-68K on the Macintosh Plus      */
/*                                                                      */
/*      Calls every BIOS and BDOS function and reports a line per       */
/*      check, PASS or FAIL, out of the modem port (BIOS PUNCH) and on  */
/*      the screen.  tests/run.py runs it in izmac, which writes what   */
/*      the port sends to a file, and reads the lines.  Some lines are  */
/*      CHECK lines, which the runner itself checks: they carry what a  */
/*      call sent out of the port.                                      */
/*                                                                      */
/*      Three phases, because some calls end the program:               */
/*        TESTS      everything that returns, then BDOS 47 chains to    */
/*        TESTS P2   which puts "TESTS P3" in the event queue and calls */
/*                   BIOS 1, the warm boot, after which the CCP runs    */
/*        TESTS P3   which ends with BDOS 0.                            */
/*      BIOS 0, the cold boot, is the boot itself.                      */
/*                                                                      */
/*      Keys are posted into the Mac event queue with _PPostEvent, the  */
/*      way the ROM keyboard driver posts them, so the console input    */
/*      tests need nobody at the keyboard.  The runner sends "R!" to    */
/*      the modem port for the READER tests.                            */
/*                                                                      */
/*      Expects the disk tests/run.py makes: the system disk with       */
/*      the US layout and white background, and TESTS.68K and SETUP.68K */
/*      on it.  Alcyon C.                                               */
/************************************************************************/

#define LONG    long
#define WORD    short
#define BYTE    char
#define REG     register

extern LONG bdos(), bios(), ppost(), flushev(), getsr(), divz(), tsuper();
extern zhand(), zhandr();
extern LONG zcount;
extern WORD kbnum;      /* layouts.s: the layouts SETUP offers */
extern BYTE kblist[];

#define BD(f, p)        bdos((LONG)(f), (LONG)(p))
#define BI(f, a, b)     bios((LONG)(f), (LONG)(a), (LONG)(b))

#define KSIZE   1024    /* a keyboard layout table */
#define CFGSZ   16      /* the settings before it */
#define SHIFT   0x0200  /* event modifiers */
#define CAPS    0x0400
#define OPTION  0x0800
#define CMD     0x0100
#define KEYDOWN 3L      /* event code */
#define EOF     0x1a

WORD    npass, nfail;
WORD    quiet;  /* nothing on the screen: it is under test */
BYTE    *basepg;

/************************************************************************/
/*      Reporting                                                       */
/************************************************************************/

outc(c)
WORD c;
{
        BI(6, c & 0xff, 0);             /* PUNCH: the modem port */
        if (!quiet) BI(4, c & 0xff, 0); /* CONOUT */
}

outs(s)
REG BYTE *s;
{
        while (*s) outc(*s++);
}

puthex(v)
LONG v;
{
        REG WORD i, d;

        outs("$");
        for (i = 28; i >= 0; i -= 4) {
                d = (v >> i) & 15;
                if (d || i == 0 || (v >> i) != 0) outc(d < 10 ? '0' + d : 'A' + d - 10);
        }
}

putdec(v)
WORD v;
{
        if (v >= 10) putdec(v / 10);
        outc('0' + v % 10);
}

/* a check: PASS or FAIL name */
t(name, ok)
BYTE *name;
WORD ok;
{
        if (ok) npass++;
        else nfail++;
        outs(ok ? "PASS " : "FAIL ");
        outs(name);
        outs("\r\n");
}

/* a check of a value: on failure the value got and the one wanted */
v(name, got, want)
BYTE *name;
LONG got, want;
{
        if (got == want) {
                t(name, 1);
                return;
        }
        nfail++;
        outs("FAIL ");
        outs(name);
        outs(": got ");
        puthex(got);
        outs(" want ");
        puthex(want);
        outs("\r\n");
}

copy(to, from, n)
REG BYTE *to, *from;
REG WORD n;
{
        while (n-- > 0) *to++ = *from++;
}

WORD same(a, b, n)
REG BYTE *a, *b;
REG WORD n;
{
        while (n-- > 0) if (*a++ != *b++) return 0;
        return 1;
}

/************************************************************************/
/*      Keys                                                            */
/************************************************************************/

/* post a key down with raw key code k and modifiers m */
post(k, m)
WORD k, m;
{
        ppost(KEYDOWN, ((LONG)k << 8) | 1L, (LONG)m);
}

/* post a key and read it with BIOS CONIN; a LONG, as v() takes */
LONG key(k, m)
WORD k, m;
{
        post(k, m);
        return BI(3, 0, 0) & 0xffL;
}

/* the settings block in the BIOS, through BIOS 50 */
BYTE *settings()
{
        return (BYTE *)(BI(50, 0, 0) + 4);
}

/* the layout table of the layout named n in layouts.s */
BYTE *layout(n)
BYTE *n;
{
        REG WORD i;

        for (i = 0; i < kbnum; i++)
                if (same(&kblist[i * KSIZE], n, 3)) return &kblist[i * KSIZE];
        return (BYTE *)0;
}

BYTE    savedkb[KSIZE];

tconin()
{
        REG BYTE *kb, *es;

        outs("-- BIOS 2 CONST, 3 CONIN: keys posted in the event queue\r\n");
        flushev(0x0000ffffL);
        v("bios02 const, nothing typed", BI(2, 0, 0) & 0xff, 0L);
        post(0x00, 0);
        v("bios02 const, a key waiting", BI(2, 0, 0) & 0xff, 0xffL);
        v("bios03 conin a", BI(3, 0, 0) & 0xff, (LONG)'a');
        v("bios02 const, after reading it", BI(2, 0, 0) & 0xff, 0L);

        kb = settings() + CFGSZ;
        t("layout at boot is US", same(kb, "US", 3));
        v("bios03 US shift-a", key(0x00, SHIFT), (LONG)'A');
        v("bios03 US caps lock a", key(0x00, CAPS), (LONG)'A');
        v("bios03 US caps lock 1", key(0x12, CAPS), (LONG)'1');
        v("bios03 US shift-2", key(0x13, SHIFT), (LONG)'@');
        v("bios03 US command-c is ^C", key(0x08, CMD), 3L);
        v("bios03 US option-c is ^C", key(0x08, OPTION), 3L);
        v("bios03 US command-[ is ESC", key(0x21, CMD), 27L);
        /* command-shift-2 ejects B:, which is empty: harmless */
        post(0x13, CMD | SHIFT);
        v("bios02 command-shift-2 ejects and is no key", BI(2, 0, 0) & 0xff, 0L);
        post(0x13, CMD | SHIFT);
        v("bios03 command-shift-2 gives no character", key(0x00, 0), (LONG)'a');
        v("bios52 A: keeps its disk", BI(52, 0, 0), 1L);
        v("bios03 US command-space is NUL", key(0x31, CMD), 0L);
        v("bios03 US return", key(0x24, 0), 13L);
        v("bios03 US backspace", key(0x33, 0), 8L);
        v("bios03 US tab", key(0x30, 0), 9L);
        v("bios03 keypad enter is CR", key(0x4c, 0), 13L);
        v("bios03 keypad 0", key(0x52, 0), (LONG)'0');
        v("bios03 keypad clear is ESC", key(0x47, 0), 27L);
        v("bios03 left arrow is BS", key(0x46, 0), 8L);
        v("bios03 right arrow", key(0x42, 0), 0x1dL);
        v("bios03 keypad + (shift-left)", key(0x46, SHIFT), (LONG)'+');

        es = layout("ES");
        t("layouts.s has ES", es != (BYTE *)0);
        if (es == (BYTE *)0) return;
        copy(savedkb, kb, KSIZE);
        BI(50, 0, 0);
        copy(kb, es, KSIZE);
        /* the keycaps of the Spanish Plus keyboard, by the US key there */
        v("bios03 ES n tilde", key(0x29, 0), 0xf1L);
        v("bios03 ES shift N tilde", key(0x29, SHIFT), 0xd1L);
        v("bios03 ES caps lock N tilde", key(0x29, CAPS), 0xd1L);
        v("bios03 ES shift-1 is inverted !", key(0x12, SHIFT), 0xa1L);
        v("bios03 ES shift-2 is inverted ?", key(0x13, SHIFT), 0xbfL);
        v("bios03 ES shift-6 is /", key(0x16, SHIFT), (LONG)'/');
        v("bios03 ES shift-0 is )", key(0x1d, SHIFT), (LONG)')');
        v("bios03 ES - and shift _", key(0x1b, SHIFT), (LONG)'_');
        v("bios03 ES = and shift +", key(0x18, SHIFT), (LONG)'+');
        v("bios03 ES the top left key is c cedilla", key(0x32, 0), 0xe7L);
        v("bios03 ES shift: C cedilla", key(0x32, SHIFT), 0xc7L);
        v("bios03 ES US ] is [", key(0x1e, 0), (LONG)'[');
        v("bios03 ES US ' is ]", key(0x27, 0), (LONG)']');
        v("bios03 ES shift: }", key(0x27, SHIFT), (LONG)'}');
        v("bios03 ES shift-comma is ?", key(0x2b, SHIFT), (LONG)'?');
        v("bios03 ES shift-dot is !", key(0x2f, SHIFT), (LONG)'!');
        v("bios03 ES US / is ;", key(0x2c, 0), (LONG)';');
        v("bios03 ES shift: colon", key(0x2c, SHIFT), (LONG)':');
        v("bios03 ES US \\ is '", key(0x2a, 0), (LONG)'\'');
        v("bios03 ES shift: double quote", key(0x2a, SHIFT), (LONG)'"');
        v("bios03 ES shift-acute is o ordinal", key(0x21, SHIFT), 0xbaL);
        v("bios03 ES option-g is @", key(0x05, OPTION), (LONG)'@');
        v("bios03 ES option-6 is backslash", key(0x16, OPTION), (LONG)'\\');
        v("bios03 ES option-7 is |", key(0x1a, OPTION), (LONG)'|');
        v("bios03 ES option-comma is <", key(0x2b, OPTION), (LONG)'<');
        v("bios03 ES return", key(0x24, 0), 13L);
        v("bios03 ES z", key(0x06, 0), (LONG)'z');
        v("bios03 ES command-c", key(0x08, CMD), 3L);
        v("bios03 ES option-a, no character: ^A", key(0x00, OPTION), 1L);
        post(0x21, 0);
        v("bios03 ES dead acute + a", key(0x00, 0), 0xe1L);
        post(0x1e, OPTION | SHIFT);
        v("bios03 ES dead circumflex + e", key(0x0e, 0), 0xeaL);
        post(0x1e, OPTION);
        v("bios03 ES dead grave + a", key(0x00, 0), 0xe0L);
        post(0x21, OPTION | SHIFT);
        v("bios03 ES dead diaeresis + u", key(0x20, 0), 0xfcL);
        post(0x21, 0);
        v("bios03 ES dead acute + space", key(0x31, 0), 0xb4L);
        post(0x21, 0);
        v("bios03 ES dead acute + x: the accent", key(0x07, 0), 0xb4L);
        v("bios02 ES then a key is waiting", BI(2, 0, 0) & 0xff, 0xffL);
        v("bios03 ES then the x", BI(3, 0, 0) & 0xff, (LONG)'x');
        /* British, German and French: Apple's, from tools/keyboards */
        copy(kb, layout("UK"), KSIZE);
        v("bios03 UK shift-3 is pound", key(0x14, SHIFT), 0xa3L);
        v("bios03 UK option-3 is #", key(0x14, OPTION), (LONG)'#');
        v("bios03 UK top left is `", key(0x32, 0), (LONG)'`');
        v("bios03 UK shift: ~", key(0x32, SHIFT), (LONG)'~');
        v("bios03 UK US \\ key is \\", key(0x2a, 0), (LONG)'\\');
        post(0x0e, OPTION);
        v("bios03 UK dead acute + e", key(0x0e, 0), 0xe9L);
        copy(kb, layout("DE"), KSIZE);
        v("bios03 DE y and z swapped: z", key(0x10, 0), (LONG)'z');
        v("bios03 DE y and z swapped: y", key(0x06, 0), (LONG)'y');
        v("bios03 DE command-z on the Z key", key(0x10, CMD), 26L);
        v("bios03 DE sharp s", key(0x1b, 0), 0xdfL);
        v("bios03 DE u umlaut", key(0x21, 0), 0xfcL);
        v("bios03 DE shift-2 is double quote", key(0x13, SHIFT), (LONG)'"');
        v("bios03 DE < beside space", key(0x2a, 0), (LONG)'<');
        v("bios03 DE option-shift-1 is @", key(0x12, OPTION | SHIFT), (LONG)'@');
        v("bios03 DE option-7 is |", key(0x1a, OPTION), (LONG)'|');
        v("bios03 DE option-n is ~", key(0x2d, OPTION), (LONG)'~');
        post(0x18, 0);
        v("bios03 DE dead acute + e", key(0x0e, 0), 0xe9L);
        copy(kb, layout("FR"), KSIZE);
        v("bios03 FR a where US q is", key(0x0c, 0), (LONG)'a');
        v("bios03 FR q where US a is", key(0x00, 0), (LONG)'q');
        v("bios03 FR 1 is &", key(0x12, 0), (LONG)'&');
        v("bios03 FR shift-1 is 1", key(0x12, SHIFT), (LONG)'1');
        v("bios03 FR 2 is e acute", key(0x13, 0), 0xe9L);
        v("bios03 FR command-a on the A key", key(0x0c, CMD), 1L);
        v("bios03 FR top left: shift is pound", key(0x32, SHIFT), 0xa3L);
        v("bios03 FR option-top left is @", key(0x32, OPTION), (LONG)'@');
        post(0x21, 0);
        v("bios03 FR dead circumflex + o", key(0x1f, 0), 0xf4L);
        BI(50, 0, 0);
        copy(kb, savedkb, KSIZE);
        v("bios03 back to US", key(0x00, 0), (LONG)'a');
}

/************************************************************************/
/*      The screen: BIOS 4 CONOUT, looked at in screen memory           */
/************************************************************************/

#define SCRNBASE (*(BYTE **)0x824L)
#define RB      64
#define XOFF    16
#define DEL     0x7f    /* drawn as a solid block */

WORD    yoff, fonth, cellh;

co(c)
WORD c;
{
        BI(4, c & 0xff, 0);
}

at(r, c)
WORD r, c;
{
        co(27);
        co('Y');
        co(32 + r);
        co(32 + c);
}

/* the 6 pixels at column x, screen line y */
WORD pix6(x, y)
WORD x, y;
{
        REG BYTE *p;
        REG WORD w;

        p = SCRNBASE + (LONG)y * RB + (x >> 3);
        w = ((p[0] & 0xff) << 8) | (p[1] & 0xff);
        return (w >> (10 - (x & 7))) & 0x3f;
}

/* 0 if the cell at row r, column c is blank, 2 if solid, 1 if neither */
WORD cell(r, c)
WORD r, c;
{
        REG WORD i, n, b;

        n = 0;
        for (i = 0; i < fonth; i++) {
                b = pix6(XOFF + c * 6, yoff + r * cellh + i);
                if (b == 0x3f) n++;
                else if (b) return 1;
        }
        if (n == 0) return 0;
        return n == fonth ? 2 : 1;
}

/* is screen line y all background but the corners? */
WORD blank(y, bg)
WORD y, bg;
{
        REG BYTE *p;
        REG WORD i;

        p = SCRNBASE + (LONG)y * RB;
        for (i = 1; i < RB - 1; i++) if ((p[i] & 0xff) != bg) return 0;
        return 1;
}

/* the cells looked at after drawing: row, column, what should be there */
struct want {
        WORD r, c, state;
        BYTE *name;
} want[] = {
        5, 5, 1, "bios04 A is drawn",
        5, 6, 0, "bios04 the cell after it is blank",
        3, 79, 2, "bios04 column 79",
        4, 0, 2, "bios04 wraps to the next line",
        6, 0, 0, "bios04 CR goes to column 0",
        6, 1, 2, "bios04 CR leaves the rest",
        8, 3, 2, "bios04 LF goes down a line",
        9, 4, 2, "bios04 BS goes back",
        10, 8, 2, "bios04 TAB goes to column 8",
        11, 10, 2, "bios04 ESC A goes up",
        13, 20, 2, "bios04 ESC B goes down",
        12, 31, 2, "bios04 ESC C goes right",
        12, 39, 2, "bios04 ESC D goes left",
        2, 6, 2, "bios04 BEL does not move",
        2, 10, 2, "bios04 other controls are ignored",
        2, 20, 2, "bios04 ESC Y off the screen is ignored",
        2, 30, 1, "bios04 ISO 8859-1 n tilde is drawn",
        2, 32, 2, "bios04 $80-$9F drawn as a block",
        0, 0, 2, "bios04 ESC H goes home",
        14, 0, 2, "bios04 ESC K keeps what is before",
        14, 2, 0, "bios04 ESC K clears to the end of the line",
        15, 0, 2, "bios04 ESC J keeps what is before",
        16, 5, 0, "bios04 ESC J clears the lines below",
        17, 0, 2, "bios04 H19 ESC p draws reversed",
        17, 1, 0, "bios04 H19 ESC q draws normal again",
        18, 0, 0, "bios04 H19 ESC l clears the line before",
        18, 2, 0, "bios04 H19 ESC l and after",
        19, 0, 0, "bios04 H19 ESC o clears to the cursor",
        19, 2, 0, "bios04 H19 ESC o the cursor too",
        19, 3, 2, "bios04 H19 ESC o keeps what is after",
        20, 0, 0, "bios04 H19 ESC L leaves a blank line",
        21, 0, 2, "bios04 H19 ESC L moves the line down",
        22, 5, 2, "bios04 H19 ESC L and the ones below",
        8, 70, 2, "bios04 H19 ESC j ESC k back to the cursor",
        2, 40, 2, "bios04 H19 ESC x takes one more character",
};
#define NCELL   (sizeof(want) / sizeof(want[0]))
WORD    got[NCELL];

tscreen()
{
        REG WORD y, ok, i;
        REG BYTE *p, *cfg;
        WORD sc1, sc2, sc3, dl1, dl2, ri1, ri2;

        outs("-- BIOS 4 CONOUT, read back from screen memory\r\n");
        quiet = 1;
        co(26); /* ^Z: clear */
        ok = 1;
        for (y = 0; y < 342; y++) if (!blank(y, 0)) ok = 0;
        p = SCRNBASE;
        at(0, 0);
        co(DEL);
        /* find the geometry from the block */
        for (y = 0; y < 60 && pix6(XOFF, y) != 0x3f; y++)
                ;
        yoff = y;
        while (y < 80 && pix6(XOFF, y) == 0x3f) y++;
        fonth = y - yoff;
        at(1, 0);
        co(DEL);
        for (y = yoff + fonth; y < 120 && pix6(XOFF, y) != 0x3f; y++)
                ;
        cellh = y - yoff;
        quiet = 0;
        t("bios04 ^Z clears the screen", ok);
        t("bios04 rounded corners on white",
            (p[0] & 0xff) == 0xf8 && (p[RB - 1] & 0xff) == 0x1f &&
            (p[341 * RB] & 0xff) == 0xf8 && (p[4 * RB] & 0xff) == 0x80);
        t("bios04 font 13 high in 14 lines, or 11 in 11",
            (fonth == 13 && cellh == 14) || (fonth == 11 && cellh == 11));
        v("bios04 24 rows centred", (LONG)yoff, (LONG)((342 - 24 * cellh) / 2));
        if (cellh == 0) return;

        /* draw, read every cell, and only then report: the report goes on
           the screen too, and would write over what is still to be read */
        quiet = 1;
        co(26);
        at(5, 5); co('A');
        at(3, 79); co(DEL); co(DEL);
        at(6, 0); co(DEL); co(DEL); co(13); co(' ');
        at(7, 3); co(10); co(DEL);
        at(9, 5); co(8); co(DEL);
        at(10, 1); co(9); co(DEL);
        at(12, 10); co(27); co('A'); co(DEL);
        at(12, 20); co(27); co('B'); co(DEL);
        at(12, 30); co(27); co('C'); co(DEL);
        at(12, 40); co(27); co('D'); co(DEL);
        at(2, 6); co(7); co(DEL);
        at(2, 10); co(1); co(DEL);
        at(2, 20); co(27); co('Y'); co(32 + 50); co(32 + 90); co(DEL);
        at(2, 30); co(0xf1);
        at(2, 32); co(0x85);
        at(4, 40); co(27); co('H'); co(DEL);
        at(14, 0); co(DEL); co(DEL); co(DEL);
        at(14, 1); co(27); co('K');
        at(15, 0); co(DEL);
        at(16, 5); co(DEL);
        at(15, 3); co(27); co('J');
        at(17, 0); co(27); co('p'); co(' '); co(27); co('q'); co(' ');
        at(18, 0); co(DEL); co(DEL); co(DEL);
        at(18, 1); co(27); co('l');
        at(19, 0); co(DEL); co(DEL); co(DEL); co(DEL);
        at(19, 2); co(27); co('o');
        at(20, 0); co(DEL);
        at(21, 5); co(DEL);
        at(20, 3); co(27); co('L');
        at(8, 70); co(27); co('j'); at(0, 60); co(27); co('k'); co(DEL);
        at(2, 39); co(27); co('x'); co('1'); co(' '); co(DEL);
        for (i = 0; i < NCELL; i++) got[i] = cell(want[i].r, want[i].c);
        at(23, 0); co(DEL); co(10);
        sc1 = cell(22, 0);
        sc2 = cell(23, 0);
        co(27); co('E');
        sc3 = cell(3, 79);
        at(5, 0); co(DEL);
        at(6, 1); co(DEL);
        at(5, 4); co(27); co('M');      /* H19 delete line */
        dl1 = cell(5, 0);
        dl2 = cell(5, 1);
        at(0, 9); co(27); co('I');      /* reverse LF on the top line */
        ri1 = cell(6, 1);
        ri2 = cell(0, 1);
        co(26);
        quiet = 0;
        for (i = 0; i < NCELL; i++)
                v(want[i].name, (LONG)got[i], (LONG)want[i].state);
        v("bios04 LF on the last line scrolls", (LONG)sc1, 2L);
        v("bios04 and clears the last line", (LONG)sc2, 0L);
        v("bios04 ESC E clears the screen", (LONG)sc3, 0L);
        v("bios04 H19 ESC M deletes the line", (LONG)dl1, 0L);
        v("bios04 H19 ESC M moves the ones below up", (LONG)dl2, 2L);
        v("bios04 ESC I on the top line scrolls down", (LONG)ri1, 2L);
        v("bios04 ESC I and clears the top line", (LONG)ri2, 0L);

        /* black background, through the settings in the BIOS */
        cfg = settings();
        quiet = 1;
        cfg[3] = 1;     /* cfg[1], the video word */
        co(26);
        ok = blank(100, 0xff) && (p[0] & 0xff) == 0xff;
        at(1, 1); co(DEL);
        y = cell(1, 1);
        cfg[3] = 0;
        co(26);
        quiet = 0;
        t("bios04 black background, no corners", ok);
        v("bios04 black background: a block is drawn inverted", (LONG)y, 0L);
        t("bios04 back to white", blank(100, 0));
}

/************************************************************************/
/*      The other BIOS functions                                        */
/************************************************************************/

BYTE    sec[128], sec2[128];

/* read or write track trk, sector s of the current disk */
LONG rdsec(trk, s, buf)
WORD trk, s;
BYTE *buf;
{
        BI(10, trk, 0);
        BI(11, s, 0);
        BI(12, buf, 0);
        return BI(13, 0, 0);
}

LONG wrsec(trk, s, buf, mode)
WORD trk, s, mode;
BYTE *buf;
{
        BI(10, trk, 0);
        BI(11, s, 0);
        BI(12, buf, 0);
        return BI(14, mode, 0);
}

tbios()
{
        REG LONG dph, old, r;
        REG WORD *dpb, i, ok;
        REG LONG *mrt;
        BYTE *cfg;

        outs("-- BIOS 5-22, 50-52\r\n");
        v("bios15 listst: the printer port is ready", BI(15, 0, 0), 0xffL);
        BI(5, 'L', 0);
        t("bios05 list returns", 1);
        outs("CHECK bios06 punch [");
        BI(6, 'O', 0);
        BI(6, 'K', 0);
        outs("]\r\n");
        v("bios07 reader: what came in on the modem port", BI(7, 0, 0) & 0xff,
            (LONG)'R');

        BI(8, 0, 0);
        t("bios08 home returns", 1);
        dph = BI(9, 0, 0);
        t("bios09 seldsk A:", dph != 0L);
        dpb = *(WORD **)(dph + 14);
        t("bios09 the disk parameters of an 800K disk",
            dpb[0] == 64 && ((BYTE *)dpb)[2] == 4 && ((BYTE *)dpb)[3] == 15 &&
            dpb[3] == 367 && dpb[4] == 127 && dpb[7] == 8);
        t("bios09 seldsk B:", BI(9, 1, 0) != 0L);
        v("bios09 seldsk F: does not exist", BI(9, 5, 0), 0L);
        BI(9, 0, 0);

        v("bios16 sectran: none", BI(16, 5, 0), 5L);
        v("bios13 read the boot blocks", rdsec(0, 0, sec), 0L);
        t("bios13 they start with LK", sec[0] == 'L' && sec[1] == 'K');
        v("bios13 read the directory", rdsec(8, 0, sec), 0L);
        t("bios13 its first entry looks like one",
            (sec[0] & 0xff) == 0xe5 || (sec[0] & 0xff) < 16);

        /* the last sector of the boot tracks, past the end of CP/M */
        v("bios13 read a spare sector", rdsec(7, 63, sec), 0L);
        for (i = 0; i < 128; i++) sec2[i] = i ^ 0x5a;
        v("bios14 write it", wrsec(7, 63, sec2, 0), 0L);
        v("bios21 flush", BI(21, 0, 0), 0L);
        for (i = 10; i < 15; i++) rdsec(i, 0, sec2);    /* push it out */
        v("bios13 read it back", rdsec(7, 63, sec2), 0L);
        ok = 1;
        for (i = 0; i < 128; i++) if ((sec2[i] & 0xff) != ((i ^ 0x5a) & 0xff)) ok = 0;
        t("bios14 what was written came back from the disk", ok);
        v("bios14 write mode 1, the directory kind", wrsec(7, 63, sec, 1), 0L);
        for (i = 10; i < 15; i++) rdsec(i, 0, sec2);
        rdsec(7, 63, sec2);
        t("bios14 the old contents are back", same(sec, sec2, 128));
        BI(9, 1, 0);
        t("bios13 a read from B:, where there is no disk, fails",
            rdsec(0, 0, sec2) != 0L);
        BI(9, 0, 0);

        mrt = (LONG *)BI(18, 0, 0);
        t("bios18 one memory region", *(WORD *)mrt == 1);
        mrt = (LONG *)((BYTE *)mrt + 2);
        t("bios18 the program is in it",
            (LONG)basepg >= mrt[0] && (LONG)basepg < mrt[0] + mrt[1]);

        old = BI(19, 0, 0);
        BI(20, 0x55, 0);
        v("bios19 getiob what setiob set", BI(19, 0, 0) & 0xff, 0x55L);
        BI(20, old, 0);

        zcount = 0L;
        old = BI(22, 5, zhand);
        divz();
        v("bios22 setxvect: the zero divide reaches the new handler", zcount, 1L);
        v("bios22 and gives back the one it set", BI(22, 5, old), (LONG)zhand);
        r = *(LONG *)0x28L;
        BI(22, 10, zhand);
        v("bios22 the A-line vector is kept", *(LONG *)0x28L, r);
        r = *(LONG *)0x64L;
        BI(22, 25, zhand);
        v("bios22 the interrupt vectors are kept", *(LONG *)0x64L, r);

        cfg = (BYTE *)BI(50, 0, 0);
        t("bios50 settings: where CP/M starts", *(LONG *)cfg > (LONG)basepg);
        v("bios50 settings: version", (LONG)*(WORD *)(cfg + 4), 1L);
        v("bios52 there is a disk in A:", BI(52, 0, 0), 1L);
        v("bios52 there is none in B:", BI(52, 1, 0), 0L);
        v("bios53 started from a floppy: no SCSI boot area", BI(53, 0, 0), -1L);
        v("bios54 nor to write", BI(54, 0, 0), -1L);
        v("bios52 nor in F:, which does not exist", BI(52, 5, 0), 0L);
        t("bios51 eject F:, which does not exist, fails", BI(51, 5, 0) != 0L);
        BI(51, 1, 0);
        t("bios51 eject B:, which is empty, returns", 1);
        v("bios52 and A: still has its disk", BI(52, 0, 0), 1L);
        v("bios23 is not ours any more and returns 0", BI(23, 0, 0), 0L);
        v("bios17 does not exist and returns 0", BI(17, 0, 0), 0L);
}

/************************************************************************/
/*      BDOS: console and the other character devices                   */
/************************************************************************/

BYTE    line[20];

tbdoscon()
{
        REG WORD y;

        outs("-- BDOS console, reader, punch, list\r\n");
        v("bdos12 version: CP/M-68K", BD(12, 0) & 0xffff, 0x2022L);
        v("bdos11 status, nothing typed", BD(11, 0) & 0xff, 0L);
        post(0x0c, 0);
        t("bdos11 status, a key waiting", (BD(11, 0) & 0xff) != 0);
        v("bdos01 console input", BD(1, 0) & 0xff, (LONG)'q');
        outs("\r\n");
        post(0x04, 0);
        post(0x22, 0);
        post(0x24, 0);
        line[0] = 10;
        BD(10, line);
        outs("\r\n");
        t("bdos10 read console buffer", line[1] == 2 && line[2] == 'h' && line[3] == 'i');
        v("bdos06 direct status, nothing typed", BD(6, 0xfe) & 0xff, 0L);
        post(0x06, 0);
        t("bdos06 direct status, a key waiting", (BD(6, 0xfe) & 0xff) != 0);
        v("bdos06 direct input", BD(6, 0xff) & 0xff, (LONG)'z');
        v("bdos03 reader", BD(3, 0) & 0xff, (LONG)'!');
        outs("CHECK bdos04 punch [");
        BD(4, 'O');
        BD(4, 'K');
        outs("]\r\n");
        BD(5, 'L');
        t("bdos05 list returns", 1);
        BD(8, 0x33);
        v("bdos07 get iobyte what bdos08 set", BD(7, 0) & 0xff, 0x33L);
        BD(8, 0);

        quiet = 1;
        at(20, 0);
        BD(2, 27); BD(2, 'Y'); BD(2, 32 + 21); BD(2, 32 + 5); BD(2, DEL);
        BD(9, "\033Y\066\052\177$");    /* row 22, column 10 */
        BD(6, 27); BD(6, 'Y'); BD(6, 32 + 23); BD(6, 32 + 2); BD(6, DEL);
        y = cell(21, 5) == 2 && cell(22, 10) == 2 && cell(23, 2) == 2;
        co(26);
        quiet = 0;
        t("bdos02 bdos09 bdos06 output reach the screen", y);
}

/************************************************************************/
/*      BDOS: disks and files                                           */
/************************************************************************/

BYTE    fcb[36], fcb2[36];
BYTE    dma[128], rec[128];

setfcb(f, name)
REG BYTE *f, *name;
{
        REG WORD i;

        for (i = 0; i < 36; i++) f[i] = 0;
        for (i = 0; i < 11; i++) f[i + 1] = name[i];
}

/* the random record field: r0 is the most significant byte */
setrr(f, n)
BYTE *f;
LONG n;
{
        f[33] = n >> 16;
        f[34] = n >> 8;
        f[35] = n;
}

LONG getrr(f)
BYTE *f;
{
        return ((f[33] & 0xffL) << 16) | ((f[34] & 0xffL) << 8) | (f[35] & 0xffL);
}

fill(n)
WORD n;
{
        REG WORD i;

        for (i = 0; i < 128; i++) rec[i] = n * 7 + i;
}

WORD isfill(n)
WORD n;
{
        REG WORD i;

        for (i = 0; i < 128; i++) if (dma[i] != (BYTE)(n * 7 + i)) return 0;
        return 1;
}

/* the big-endian word at p: *(WORD *)&a[k] is miscompiled by Alcyon C */
LONG getw(p)
BYTE *p;
{
        return ((p[0] & 0xffL) << 8) | (p[1] & 0xffL);
}

LONG freesp()
{
        BD(46, 0);      /* into the DMA buffer */
        return *(LONG *)dma;
}

/* how many directory entries match fcb f: BDOS 17 and 18 */
WORD count(f)
BYTE *f;
{
        REG WORD n, r;

        n = 0;
        for (r = BD(17, f) & 0xff; r != 0xff; r = BD(18, f) & 0xff) n++;
        return n;
}

tfiles()
{
        REG WORD i, ok;
        REG LONG r, free0;
        BYTE *e;

        outs("-- BDOS disks and files\r\n");
        BD(13, 0);
        v("bdos14 select A:", BD(14, 0) & 0xff, 0L);
        v("bdos25 current disk", BD(25, 0) & 0xff, 0L);
        t("bdos24 login vector has A:", (BD(24, 0) & 1) != 0);
        BD(26, dma);
        setfcb(fcb, "TEST1   TMP");
        BD(19, fcb);
        setfcb(fcb, "TEST2   TMP");
        BD(19, fcb);
        free0 = freesp();
        t("bdos46 free space", free0 > 0L && free0 <= 368L * 16);

        setfcb(fcb, "TEST1   TMP");
        t("bdos22 make file", (BD(22, fcb) & 0xff) != 0xff);
        ok = 1;
        for (i = 0; i < 40; i++) {
                fill(i);
                copy(dma, rec, 128);
                if (BD(21, fcb) & 0xff) ok = 0;
        }
        t("bdos21 write 40 records", ok);
        t("bdos16 close", (BD(16, fcb) & 0xff) != 0xff);
        v("bdos46 three blocks less free", freesp(), free0 - 48L);

        setfcb(fcb, "TEST1   TMP");
        t("bdos15 open", (BD(15, fcb) & 0xff) != 0xff);
        v("bdos15 record count", (LONG)(fcb[15] & 0xff), 40L);
        ok = 1;
        for (i = 0; i < 40; i++)
                if ((BD(20, fcb) & 0xff) || !isfill(i)) ok = 0;
        t("bdos20 read 40 records back", ok);
        v("bdos20 then the end of the file", BD(20, fcb) & 0xff, 1L);
        BD(35, fcb);
        v("bdos35 file size", getrr(fcb), 40L);
        setrr(fcb, 17L);
        v("bdos33 read random", BD(33, fcb) & 0xff, 0L);
        t("bdos33 record 17", isfill(17));
        fill(50);
        copy(dma, rec, 128);
        setrr(fcb, 50L);
        v("bdos34 write random past the end", BD(34, fcb) & 0xff, 0L);
        BD(16, fcb);    /* the size is the directory's */
        setfcb(fcb, "TEST1   TMP");
        BD(35, fcb);
        v("bdos35 file size after it, once closed", getrr(fcb), 51L);
        BD(15, fcb);
        setrr(fcb, 50L);
        BD(33, fcb);
        t("bdos33 record 50", isfill(50));
        setrr(fcb, 100L);
        t("bdos33 read random, a block never written", (BD(33, fcb) & 0xff) != 0);
        fill(66);
        copy(dma, rec, 128);
        setrr(fcb, 66L);
        v("bdos40 write random with zero fill", BD(40, fcb) & 0xff, 0L);
        setrr(fcb, 65L);
        BD(33, fcb);
        ok = 1;
        for (i = 0; i < 128; i++) if (dma[i]) ok = 0;
        t("bdos40 the rest of the new block is zero", ok);
        BD(16, fcb);

        setfcb(fcb, "TEST1   TMP");
        BD(15, fcb);
        for (i = 0; i < 5; i++) BD(20, fcb);
        BD(36, fcb);
        v("bdos36 set random record from the sequential position", getrr(fcb), 5L);
        BD(16, fcb);

        setfcb(fcb, "TEST2   TMP");
        BD(22, fcb);
        BD(16, fcb);
        setfcb(fcb, "TEST?   TMP");
        v("bdos17 bdos18 search TEST?.TMP", (LONG)count(fcb), 2L);
        setfcb(fcb, "TEST2   TMP");
        setfcb(fcb2, "TEST3   TMP");
        copy(&fcb[16], fcb2, 12);
        t("bdos23 rename", (BD(23, fcb) & 0xff) != 0xff);
        setfcb(fcb, "TEST2   TMP");
        v("bdos23 the old name is gone", (LONG)count(fcb), 0L);
        setfcb(fcb, "TEST3   TMP");
        v("bdos23 the new name is there", (LONG)count(fcb), 1L);

        fcb[1] |= 0x80; /* f1' */
        fcb[9] |= 0x80; /* t1': read only */
        t("bdos30 set file attributes", (BD(30, fcb) & 0xff) != 0xff);
        setfcb(fcb, "TEST3   TMP");
        r = BD(17, fcb) & 0xff;
        e = &dma[(WORD)r * 32];
        t("bdos30 the attributes are in the directory",
            r != 0xff && (e[1] & 0x80) && (e[9] & 0x80));
        setfcb(fcb, "TEST3   TMP");
        BD(30, fcb);
        r = BD(17, fcb) & 0xff;
        e = &dma[(WORD)r * 32];
        t("bdos30 and cleared again", r != 0xff && !(e[1] & 0x80) && !(e[9] & 0x80));

        setfcb(fcb, "TEST1   TMP");
        t("bdos19 delete", (BD(19, fcb) & 0xff) != 0xff);
        setfcb(fcb, "TEST3   TMP");
        BD(19, fcb);
        setfcb(fcb, "TEST1   TMP");
        v("bdos15 open a deleted file fails", BD(15, fcb) & 0xff, 0xffL);
        v("bdos46 all the space is back", freesp(), free0);

        BD(31, dma);    /* the DPB, to the address given */
        v("bdos31 disk parameters: SPT", getw(dma), 64L);
        v("bdos31 BSH", (LONG)dma[2], 4L);
        v("bdos31 BLM", (LONG)dma[3], 15L);
        v("bdos31 EXM", (LONG)dma[4], 0L);
        v("bdos31 DSM", getw(&dma[6]), 367L);
        v("bdos31 DRM", getw(&dma[8]), 127L);
        v("bdos31 OFF", getw(&dma[14]), 8L);

        BD(28, 0);
        t("bdos28 bdos29 write protect A:", (BD(29, 0) & 1) != 0);
        v("bdos37 reset drive A:", BD(37, 1) & 0xff, 0L);
        v("bdos37 no longer read only", BD(29, 0) & 1, 0L);

        v("bdos32 user number", BD(32, 0xff) & 0xff, 0L);
        BD(32, 3);
        v("bdos32 set user 3", BD(32, 0xff) & 0xff, 3L);
        setfcb(fcb, "USR3    TMP");
        BD(22, fcb);
        BD(16, fcb);
        BD(32, 0);
        setfcb(fcb, "USR3    TMP");
        v("bdos32 user 0 does not see the files of user 3", (LONG)count(fcb), 0L);
        BD(32, 3);
        setfcb(fcb, "USR3    TMP");
        v("bdos32 user 3 does", (LONG)count(fcb), 1L);
        BD(19, fcb);
        BD(32, 0);
        v("bdos48 flush buffers", BD(48, 0) & 0xff, 0L);
}

/************************************************************************/
/*      BDOS: programs and the system                                   */
/************************************************************************/

struct bpb {
        WORD func;
        LONG p1, p2;
} bpb;

struct epb {
        WORD vec;
        LONG newv, oldv;
} epb;

struct tpab {
        WORD flags;
        LONG low, high;
} tpab;

struct lpb {
        BYTE *fcbp;
        BYTE *low, *high;
        BYTE *bp;
        BYTE *usp;
        WORD flags;
} lpb;

BYTE    loadbuf[30000];

tsystem()
{
        REG LONG r, old;
        REG BYTE *b;

        outs("-- BDOS programs and the system\r\n");
        bpb.func = 16;
        bpb.p1 = 7L;
        v("bdos50 direct BIOS call: sectran", BD(50, &bpb), 7L);
        bpb.func = 19;
        v("bdos50 direct BIOS call: getiob", BD(50, &bpb) & 0xff, BI(19, 0, 0) & 0xff);

        zcount = 0L;
        epb.vec = 5;
        epb.newv = (LONG)zhandr;
        v("bdos61 set exception vector", BD(61, &epb) & 0xffff, 0L);
        old = epb.oldv;
        divz();
        v("bdos61 the zero divide reaches the handler", zcount, 1L);
        epb.newv = old;
        BD(61, &epb);
        v("bdos61 gives back the old one", epb.oldv, (LONG)zhandr);

        tpab.flags = 0;
        BD(63, &tpab);
        t("bdos63 the TPA has the program in it",
            (LONG)basepg >= tpab.low && (LONG)basepg < tpab.high);

        setfcb(fcb, "SETUP   68K");
        t("bdos15 open SETUP.68K", (BD(15, fcb) & 0xff) != 0xff);
        lpb.fcbp = fcb;
        lpb.low = (BYTE *)(((LONG)loadbuf + 1) & ~1L);
        lpb.high = lpb.low + 29000;
        lpb.flags = 0;
        BD(26, dma);
        v("bdos59 program load", BD(59, &lpb) & 0xffff, 0L);
        b = lpb.bp;
        t("bdos59 the base page is in the memory given",
            b >= lpb.low && b < lpb.high);
        t("bdos59 so is the program text",
            *(LONG *)(b + 8) >= (LONG)lpb.low && *(LONG *)(b + 8) < (LONG)lpb.high &&
            *(LONG *)(b + 12) > 0L);
        BD(26, dma);
}

/************************************************************************/
/*      SCSI disks: tests.hda, three CPM68K partitions, C: 2M, D: 1M    */
/*      and E: 17M; on C:, HDTEST.TXT                                   */
/************************************************************************/

/* the disk parameters of drive d: spt, bsh, blm, exm, dsm, drm, al0, al1,
   cks and off as one would write them */
WORD isdpb(d, bsh, blm, exm, dsm, al0)
WORD d, bsh, blm, exm, dsm, al0;
{
        REG LONG dph;
        REG BYTE *p;

        dph = BI(9, d, 0);
        if (dph == 0L) return 0;
        p = *(BYTE **)(dph + 14);
        return getw(p) == 64 && p[2] == bsh && p[3] == blm && p[4] == exm &&
            getw(p + 6) == dsm && getw(p + 8) == 1023 &&
            (p[10] & 0xff) == al0 && p[11] == 0 &&
            getw(p + 12) == 0 && getw(p + 14) == 0;
}

/* make a file of n records on drive d, read it back, delete it */
WORD hdfile(d, n)
WORD d, n;
{
        REG WORD i, ok;

        setfcb(fcb, "HDTEST  TMP");
        fcb[0] = d + 1;
        BD(19, fcb);
        if ((BD(22, fcb) & 0xff) == 0xff) return 0;
        ok = 1;
        for (i = 0; i < n; i++) {
                fill(i);
                copy(dma, rec, 128);
                if (BD(21, fcb) & 0xff) ok = 0;
        }
        if ((BD(16, fcb) & 0xff) == 0xff) ok = 0;
        setfcb(fcb, "HDTEST  TMP");
        fcb[0] = d + 1;
        if ((BD(15, fcb) & 0xff) == 0xff) return 0;
        for (i = 0; i < n; i++)
                if ((BD(20, fcb) & 0xff) || !isfill(i)) ok = 0;
        if ((BD(20, fcb) & 0xff) == 0) ok = 0;  /* and no more */
        BD(19, fcb);
        return ok;
}

tscsi()
{
        REG WORD i, ok;

        outs("-- SCSI disks: CPM68K partitions\r\n");
        BD(26, dma);
        t("scsi C: 2M, 512 blocks of 4K", isdpb(2, 5, 31, 1, 511, 0xff));
        t("scsi D: 1M, 256 blocks of 4K, 8-bit block numbers",
            isdpb(3, 5, 31, 3, 255, 0xff));
        t("scsi E: 17M, 2176 blocks of 8K", isdpb(4, 6, 63, 3, 2175, 0xf0));
        v("scsi bios52 C: has its disk", BI(52, 2, 0), 1L);
        t("scsi bios51 C: does not eject", BI(51, 2, 0) != 0L);

        BI(9, 2, 0);
        v("scsi bios13 read the directory of C:", rdsec(0, 0, sec), 0L);
        t("scsi the first entry is HDTEST.TXT", same(&sec[1], "HDTEST  TXT", 11));
        /* the last sector of C:, past anything there */
        for (i = 0; i < 128; i++) sec2[i] = i ^ 0xa5;
        v("scsi bios14 write the last sector of C:", wrsec(255, 63, sec2, 0), 0L);
        v("scsi bios21 flush", BI(21, 0, 0), 0L);
        for (i = 10; i < 15; i++) rdsec(i, 0, sec);     /* push it out */
        for (i = 0; i < 128; i++) sec2[i] = 0;
        v("scsi bios13 read it back", rdsec(255, 63, sec2), 0L);
        ok = 1;
        for (i = 0; i < 128; i++) if ((sec2[i] & 0xff) != ((i ^ 0xa5) & 0xff)) ok = 0;
        t("scsi what was written came back from the disk", ok);
        BI(9, 0, 0);

        setfcb(fcb, "HDTEST  TXT");
        fcb[0] = 3;
        t("scsi bdos15 open C:HDTEST.TXT", (BD(15, fcb) & 0xff) != 0xff);
        v("scsi bdos20 read it", BD(20, fcb) & 0xff, 0L);
        t("scsi it holds what the build put there", same(dma, "CP/M on a SCSI disk", 19));
        t("scsi a file of 600 records on D:", hdfile(3, 600));
        t("scsi a file of 600 records on E:", hdfile(4, 600));
        BD(14, 0);
}

/************************************************************************/

/* the end of a phase */
done(p)
BYTE *p;
{
        outs("END ");
        outs(p);
        outs(" pass ");
        putdec(npass);
        outs(" fail ");
        putdec(nfail);
        outs("\r\n");
}

main(bp)
BYTE *bp;
{
        REG BYTE *tail;
        REG WORD n;

        basepg = bp;
        /* the phase: the first argument, from the default FCB, which the
           CCP fills for a chained command too (the tail it leaves empty) */
        tail = &bp[0x5d];
        n = bp[0x80] & 0xff;

        if (tail[0] == 'P' && tail[1] == '2') {
                outs("START P2\r\n");
                t("bdos47 chain ran TESTS P2", 1);
                if (n == 0)
                        outs("NOTE bdos47 the CCP passes a chained command no tail\r\n");
                /* the CCP will read this after the warm boot */
                post(0x11, 0); post(0x0e, 0); post(0x01, 0); post(0x11, 0);
                post(0x01, 0); post(0x31, 0); post(0x23, 0); post(0x14, 0);
                post(0x24, 0);
                done("P2");
                BI(1, 0, 0);    /* WBOOT */
                outs("FAIL bios01 warm boot returned\r\n");
                return;
        }
        if (tail[0] == 'P' && tail[1] == '3') {
                outs("START P3\r\n");
                t("bios01 warm boot, and the CCP ran TESTS P3", 1);
                t("bdos62 set supervisor state", (tsuper() & 0x2000) != 0);
                done("P3");
                outs("TESTS FINISHED\r\n");
                BD(0, 0);
                outs("FAIL bdos00 system reset returned\r\n");
                return;
        }

        outs("START P1\r\n");
        tconin();
        t("still in user state after the ROM traps", (getsr() & 0x2000) == 0);
        tscreen();
        tbios();
        tbdoscon();
        tfiles();
        tscsi();
        tsystem();
        done("P1");
        dma[0] = 8;     /* count, the line, a NUL */
        copy(&dma[1], "TESTS P2", 9);
        BD(26, dma);
        BD(47, 0);
        outs("FAIL bdos47 chain returned\r\n");
}
