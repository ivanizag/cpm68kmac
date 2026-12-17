/*
 *      lbios.c -- CP/M-68K 1.3 BIOS for the Lisa 2
 *
 *      Written for the DRI Alcyon C compiler: K&R C, int is 16 bits,
 *      external names are significant to 7 characters.
 *
 *      Nothing of the Lisa boot ROM is used after the boot but its beep:
 *      the console is drawn straight into the screen, the keyboard COPS
 *      is read by interrupt (lbiosa.s), and the Sony drive is driven
 *      through the floppy controller's shared memory.  The console and
 *      the disk buffering are those of the Macintosh BIOS, src/bios.
 */

#define LONG    long
#define WORD    short
#define BYTE    char
#define UBYTE   unsigned char
#define REG     register

/* what the boot ROM leaves in low memory */
#define SCRNBASE (*(LONG *)0x110L)      /* the screen, logical */

/* asm glue in lbiosa.s */
extern WORD kbdget(), fdrw(), fdcmd(), fdinit(), prorw(), beep();
extern WORD fdin();
LONG ejectdsk();
extern poweroff();

extern LONG cpmbase;
extern WORD font[];     /* FONT.S, made by tools/lisafont.py */
extern BYTE version[];  /* VERSION.S, made by tools/mkversion.py */
/* the settings, kept in the data of CP/M on the boot tracks (keys.s,
   made by tools/lisakeys.py) */
extern LONG cfgsys;     /* where CP/M starts, filled in at boot */
extern WORD cfg[];      /* cfg[0] version, cfg[1] video: 0 white, 1 black */
extern BYTE kbd[];      /* the keyboard layout table, follows cfg */
#define BLACKBG (cfg[1] & 1)

/************************************************************************/
/*      Memory region table                                             */
/************************************************************************/

struct mrt {
        WORD count;
        LONG tpalow;
        LONG tpalen;
} memtab;

WORD iobyte;

/************************************************************************/
/*      Console: 80x24 cells 9 pixels wide, on the 720x364 screen, with */
/*      the VT52 escapes and some of the Heath H19's, as on the Mac.    */
/*      The Lisa's pixels are a little narrower than they are tall: the */
/*      font is one drawn for that, 9 pixels wide (the IBM MDA's by     */
/*      default, see tools/lisafont.py), and 80 columns fill the        */
/*      screen.  Each glyph row is a word, the pixels in bits 15-7.     */
/************************************************************************/

#define COLS    80
#define ROWS    24
#define CW      9       /* cell width */
extern WORD fonth;      /* glyph rows in the font table (font.s) */
extern WORD cellh;      /* cell height: fonth plus spacing lines */
#define FH      fonth
#define CH      cellh
#define SCRH    364     /* screen lines */
#define YOFF    ((SCRH - ROWS * CH) / 2)
#define RB      90      /* screen row bytes */

BYTE    *scrn;          /* top left of the text area */
WORD    crow, ccol;     /* cursor */
WORD    escst;          /* escape sequence state */
WORD    escrow;
WORD    rvs;            /* reverse video: 0x1ff, or 0 */
WORD    srow, scol;     /* the cursor ESC j saved */
LONG    fill;           /* the background: 0 white, -1 black */

/* address of the long holding pixel column x on screen line y */
LONG *celladr(x, y)
REG WORD x, y;
{
        return (LONG *)(scrn + (LONG)y * RB + ((x >> 4) << 1));
}

drawch(c, row, col)
WORD c, row, col;
{
        REG LONG *p;
        REG WORD *g;
        REG WORD i, sh;
        REG LONG mask;
        WORD x;

        c &= 0xff;              /* ISO 8859-1: no glyphs for $80-$9F */
        if (c < 32 || (c > 126 && c < 160)) c = 127;
        g = &font[(c < 128 ? c - 32 : c - 64) * FH];
        x = col * CW;
        sh = 23 - (x & 15);
        mask = ~(0x1ffL << sh);
        p = celladr(x, row * CH);
        for (i = 0; i < FH; i++) {
                *p = (*p & mask) |
                    ((((LONG)(((*g++ >> 7) & 0x1ff) ^ rvs) << sh) ^ fill) & ~mask);
                p = (LONG *)((BYTE *)p + RB);
        }
        for (; i < CH; i++) {   /* the spacing lines */
                *p = (*p & mask) | ((((LONG)rvs << sh) ^ fill) & ~mask);
                p = (LONG *)((BYTE *)p + RB);
        }
}

/* invert a cell: the cursor */
invcell(row, col)
WORD row, col;
{
        REG LONG *p;
        REG WORD i;
        REG LONG bits;
        WORD x;

        x = col * CW;
        bits = 0x1ffL << (23 - (x & 15));
        p = celladr(x, row * CH);
        for (i = 0; i < CH; i++) {
                *p ^= bits;
                p = (LONG *)((BYTE *)p + RB);
        }
}

/* clear whole text rows [from, to); a row is CH * RB bytes, a multiple
   of 2 but maybe not of 4 */
clrrows(from, to)
WORD from, to;
{
        REG WORD *p;
        REG WORD n, f;

        p = (WORD *)(scrn + (LONG)from * CH * RB);
        n = (to - from) * (CH * RB / 2);
        f = fill;
        while (n-- > 0) *p++ = f;
}

/* erase columns [from, to) of the cursor row, never in reverse */
clrcols(from, to)
WORD from, to;
{
        REG WORD c, r;

        r = rvs;
        rvs = 0;
        for (c = from; c < to; c++) drawch(' ', crow, c);
        rvs = r;
}

clreol()
{
        clrcols(ccol, COLS);
}

/* move n text rows from row src to row dst, either way */
movrows(dst, src, n)
WORD dst, src, n;
{
        REG WORD *p, *q;
        REG LONG k;

        if (n <= 0) return;
        k = (LONG)n * (CH * RB / 2);
        if (dst < src) {
                p = (WORD *)(scrn + (LONG)dst * CH * RB);
                q = (WORD *)(scrn + (LONG)src * CH * RB);
                while (k-- > 0) *p++ = *q++;
        } else {
                p = (WORD *)(scrn + (LONG)(dst + n) * CH * RB);
                q = (WORD *)(scrn + (LONG)(src + n) * CH * RB);
                while (k-- > 0) *--p = *--q;
        }
}

/* ESC L: a blank line at the cursor row, the rest down */
insline()
{
        movrows(crow + 1, crow, ROWS - 1 - crow);
        clrrows(crow, crow + 1);
        ccol = 0;
}

/* ESC M: the cursor row out, the rest up */
delline()
{
        movrows(crow, crow + 1, ROWS - 1 - crow);
        clrrows(ROWS - 1, ROWS);
        ccol = 0;
}

scroll()
{
        movrows(0, 1, ROWS - 1);
        clrrows(ROWS - 1, ROWS);
}

linefeed()
{
        if (crow < ROWS - 1) crow++;
        else scroll();
}

clrscr()
{
        REG LONG *p;
        REG WORD n;

        fill = BLACKBG ? -1L : 0L;
        p = (LONG *)SCRNBASE;
        n = 32768 / 4;
        while (n-- > 0) *p++ = fill;
        /* the last 4 words of the page, below the 364 lines shown, are
           read at the start of the retrace and its last pixel is held
           through it: all black, or the retrace lines show (Hardware
           Manual, 4.2; the ROM's INVTST rewrote the same 4 words) */
        p = (LONG *)(SCRNBASE + 32760L);
        p[0] = p[1] = -1L;
        crow = ccol = 0;
}

cons_out(c)
REG WORD c;
{
        c &= 0xff;
        if (escst == 1) {                       /* ESC seen */
                escst = 0;
                switch (c) {
                case 'A': if (crow > 0) crow--; break;
                case 'B': if (crow < ROWS - 1) crow++; break;
                case 'C': if (ccol < COLS - 1) ccol++; break;
                case 'D': if (ccol > 0) ccol--; break;
                case 'H': crow = ccol = 0; break;
                case 'E': clrscr(); break;
                case 'J': clreol(); clrrows(crow + 1, ROWS); break;
                case 'K': clreol(); break;
                case 'Y': escst = 2; break;
                case 'I':                       /* reverse line feed */
                        if (crow > 0) crow--;
                        else { movrows(1, 0, ROWS - 1); clrrows(0, 1); }
                        break;
                /* the Heath H19's */
                case 'L': insline(); break;
                case 'M': delline(); break;
                case 'l': clrcols(0, COLS); break;     /* erase the line */
                case 'o': clrcols(0, ccol + 1); break; /* to the cursor */
                case 'b':                       /* the screen to the cursor */
                        clrrows(0, crow);
                        clrcols(0, ccol + 1);
                        break;
                case 'p': rvs = 0x1ff; break;   /* reverse video */
                case 'q': rvs = 0; break;
                case 'j': srow = crow; scol = ccol; break;
                case 'k': crow = srow; ccol = scol; break;
                case 'x':                       /* modes: one more */
                case 'y': escst = 4; break;     /* character, ignored */
                }
                return;
        }
        if (escst == 4) {
                escst = 0;
                return;
        }
        if (escst == 2) {                       /* ESC Y row */
                escrow = c - 32;
                escst = 3;
                return;
        }
        if (escst == 3) {                       /* ESC Y row col */
                escst = 0;
                if (escrow >= 0 && escrow < ROWS) crow = escrow;
                c -= 32;
                if (c >= 0 && c < COLS) ccol = c;
                return;
        }
        switch (c) {
        case 7:  beep(); break;                 /* BEL */
        case 8:  if (ccol > 0) ccol--; break;   /* BS */
        case 9:  ccol = (ccol + 8) & ~7;        /* TAB */
                 if (ccol >= COLS) ccol = COLS - 1;
                 break;
        case 10: linefeed(); break;
        case 12:                                /* FF */
        case 26: clrscr(); break;               /* ^Z, as the ADM-3A */
        case 13: ccol = 0; break;
        case 27: escst = 1; break;
        default:
                if (c < 32) break;
                drawch(c, crow, ccol);
                if (++ccol >= COLS) {
                        ccol = 0;
                        linefeed();
                }
        }
}

/************************************************************************/
/*      Keyboard.  The COPS sends a byte for each key that goes down or */
/*      up, the key code in bits 0-6 and bit 7 set when it goes down;   */
/*      other reports start with $00 (the mouse moved, two bytes more)  */
/*      or $80 (a reset: one more).  lbiosa.s queues them all.  The     */
/*      character comes from the key code, the modifiers held and the   */
/*      layout table kbd[], in the format of the Mac's (see             */
/*      tools/lisakeys.py).  The Lisa has no Control key: the Apple key */
/*      is Control, and so is Option in the US layout.  The keyboard    */
/*      does not repeat keys.                                           */
/************************************************************************/

#define CMDKEY  0x0100
#define SHIFTKEY 0x0200
#define CAPSKEY 0x0400
#define OPTKEY  0x0800

/* the modifier keys */
#define KAPPLE  0x7f
#define KSHIFT  0x7e
#define KLOCK   0x7d
#define KOPTL   0x68
#define KOPTR   0x4e

/* the layout table, see tools/lisakeys.py */
#define KFLAGS  8
#define KPLAIN  16
#define KSHIFTT 144
#define KOPT    272
#define KOPTSH  400
#define KCTL    528
#define KACCENT 656
#define KCOMP   660

WORD kpend = -1;        /* a character to give before reading a key */
WORD kdead;             /* the dead key pressed last, $80-$83, or 0 */
WORD kmods;             /* the modifiers held */
WORD kskip;             /* bytes of a report still to drop */
WORD kreset;            /* a reset code comes next */
WORD kchar = -1;        /* the character of the last key down, not taken */

/* the character of key k with modifiers m, or -1 */
WORD xlate(k, m)
REG WORD k, m;
{
        REG WORD c;

        if (k < 0 || k > 127) return -1;
        if ((m & CMDKEY) || ((m & OPTKEY) && (kbd[KFLAGS] & 1))) {
                c = kbd[KCTL + k] & 0xff;
                if (c != 0xff) return c;
                m &= ~OPTKEY;
        }
        c = 0;
        if (m & OPTKEY) {
                c = kbd[(m & SHIFTKEY ? KOPTSH : KOPT) + k] & 0xff;
                if (c == 0) {   /* none: Option works as Control */
                        c = kbd[KCTL + k] & 0xff;
                        return c == 0xff ? -1 : c;
                }
        }
        if (c == 0)
                c = kbd[(m & SHIFTKEY ? KSHIFTT : KPLAIN) + k] & 0xff;
        if (c == 0) return -1;
        if ((m & CAPSKEY) && ((c >= 'a' && c <= 'z') ||
            (c >= 0xe0 && c <= 0xfe && c != 0xf7)))
                c -= 0x20;
        return c;
}

/* a dead key d followed by c: the accented letter, or 0 */
WORD compose(d, c)
WORD d, c;
{
        REG BYTE *p;

        for (p = &kbd[KCOMP]; *p; p += 3)
                if ((p[0] & 0xff) == d && (p[1] & 0xff) == c)
                        return p[2] & 0xff;
        return 0;
}

/* the modifier bit of key k, or 0 */
WORD modbit(k)
WORD k;
{
        switch (k) {
        case KAPPLE: return CMDKEY;
        case KSHIFT: return SHIFTKEY;
        case KLOCK:  return CAPSKEY;
        case KOPTL:
        case KOPTR:  return OPTKEY;
        }
        return 0;
}

/* Apple-Shift-1 ejects the diskette, as Command-Shift-1 on the Mac,
   with the 1 above the Q or the keypad's: whenever a program reads the
   keyboard, on the key going down, and it never gives a character.  CP/M is not told: after putting in another
   diskette, ^C at the prompt reads it (EJECT does that by itself).  The
   key codes are where the keys are, whatever the layout. */
#define KEY1    0x74
#define KEYPAD1 0x4d

/* take what the COPS sent; kchar is the character of a key that went
   down, if there is one waiting */
kpoll()
{
        REG WORD b, k, m;

        while (kchar < 0 && (b = kbdget()) >= 0) {
                if (kskip) {
                        kskip--;
                        continue;
                }
                if (kreset) {                   /* $FB: the power switch */
                        kreset = 0;
                        if (b == 0xfb) shutdown();
                        continue;
                }
                if (b == 0x00) {                /* the mouse: dx dy */
                        kskip = 2;
                        continue;
                }
                if (b == 0x80) {                /* a reset code */
                        kreset = 1;
                        continue;
                }
                k = b & 0x7f;
                if (m = modbit(k)) {
                        if (b & 0x80) kmods |= m;
                        else kmods &= ~m;
                        continue;
                }
                if (!(b & 0x80)) continue;
                if ((k == KEY1 || k == KEYPAD1) &&
                    (kmods & (CMDKEY | SHIFTKEY)) ==
                    (CMDKEY | SHIFTKEY)) {
                        ejectdsk(0);
                        continue;
                }
                kchar = xlate(k, kmods);
        }
}

cons_stat()
{
        if (kpend >= 0) return 0xff;
        kpoll();
        return kchar >= 0 ? 0xff : 0;
}

/* the next key down's character, waiting for one */
WORD getkey()
{
        REG WORD c;

        while (kchar < 0) kpoll();
        c = kchar;
        kchar = -1;
        return c;
}

cons_in()
{
        REG WORD c, d, r;

        if (kpend >= 0) {
                c = kpend;
                kpend = -1;
                return c;
        }
        for (;;) {
                invcell(crow, ccol);            /* show the cursor */
                c = getkey();
                invcell(crow, ccol);
                if (kdead) {
                        d = kdead;
                        kdead = 0;
                        if (r = compose(d, c)) return r;
                        if (c != ' ' && c != d) /* the accent, then the key */
                                kpend = (c >= 0x80 && c <= 0x83) ?
                                    kbd[KACCENT + c - 0x80] & 0xff : c;
                        return kbd[KACCENT + d - 0x80] & 0xff;
                }
                if (c >= 0x80 && c <= 0x83) {   /* a dead key: wait */
                        kdead = c;
                        continue;
                }
                return c;
        }
}

/* BIOS function 50, ours: the address of the settings, for SETUP:
   where CP/M starts (a long), then cfg[] and kbd[] as saved on disk */
LONG cfginfo()
{
        kpend = -1;     /* the layout may be about to change */
        kdead = 0;
        return (LONG)&cfgsys;
}

/************************************************************************/
/*      Disks: A: is the Sony drive, 400K, through the floppy           */
/*      controller; B: is none, the Lisa 2 has one drive.  C: to H: are */
/*      the CP/M partitions of the ProFile, on the parallel port, as    */
/*      the SCSI ones of the Mac: the table at PTABLE of its block 0,   */
/*      the boot block, says where they are.  Started from the ProFile, */
/*      CP/M starts on C:.  A CP/M track is 16 blocks of 512 bytes, 64  */
/*      sectors of 128.  The diskette's format is that of the Macintosh */
/*      128K's 400K disk, tracks 0-4 the boot block and CP/M, the first */
/*      block's tag saying it starts the Lisa.  A partition's format is */
/*      that of a Mac SCSI partition of its size (tools/cpmhd.py).      */
/************************************************************************/

#define NFLOP   2       /* A: and B: */
#define NPART   6       /* C: to H: */
#define NDSK    (NFLOP + NPART)
#define TRKSZ   8192L
#define BOOTID  0xaaaa  /* the file id of the boot block's tag */
#define BOOTDVCE (*(BYTE *)0x1b3)       /* the ROM's: 1 the Sony; 2, or 0
                                           on a Lisa 2, the ProFile */
#define PTABLE  0x160   /* the partition table in the ProFile's block 0:
                           "CPMDRVS!", a word the count, a word 0, then
                           for each the first block, the blocks (longs)
                           and a name of 16 bytes */
#define PMAXB   4096    /* CP/M blocks of a partition, at most */
#define PDIR    1024    /* directory entries */

struct dpb {
        WORD    spt;
        BYTE    bsh;
        BYTE    blm;
        BYTE    exm;
        BYTE    dpbjunk;
        WORD    dsm;
        WORD    drm;
        BYTE    al0;
        BYTE    al1;
        WORD    cks;
        WORD    off;
};

struct dph {
        BYTE    *xltp;
        WORD    dphscr[3];
        BYTE    *dirbufp;
        struct dpb *dpbp;
        BYTE    *csvp;
        BYTE    *alvp;
};

/*                         spt bsh blm exm  -  dsm  drm  al0  al1 cks off */
/* 400K: 800 blocks, 50 tracks, 0-4 for the boot block and CP/M */
struct dpb dpbfl =      {  64,  4, 15,  1,  0, 179,  63, 0x80,  0, 16,  5 };

BYTE    dirbuf[128];
BYTE    csvfl[16];
BYTE    alvfl[24];
BYTE    alvpf[NPART][PMAXB / 8];

struct dph dphtab[NDSK] = {
        { 0L, {0, 0, 0}, dirbuf, &dpbfl, csvfl, alvfl },
};
struct dpb pfdpb[NPART];        /* the partitions: their formats, */
LONG    pfbase[NPART];          /*   their first blocks */
WORD    ndsk = NFLOP;           /* the drives there are */
WORD    bootdk;                 /* where CP/M starts: A:, or C: */

WORD    setdsk, settrk, setsec;
BYTE    *setdma;

/* track buffers, the least recently used one is reused */
#define NBUF    2
BYTE    trkbuf[NBUF][8192];
WORD    tbval[NBUF], tbdsk[NBUF], tbtrk[NBUF];
WORD    tbdirty[NBUF];  /* one bit per dirty 512-byte block */
WORD    tbage[NBUF];    /* last use, from tbclock */
WORD    tbclock;

/* the side, sector and track of block b of the Sony: five zones of 16
   tracks, with 12, 11, 10, 9 and 8 sectors */
LONG trksec(b)
REG WORD b;
{
        REG WORD z, n;

        for (z = 0; z < 4; z++) {
                n = (12 - z) * 16;
                if (b < n) break;
                b -= n;
        }
        n = 12 - z;
        return ((LONG)(b % n) << 8) | (z * 16 + b / n);
}

/* read or write n 512-byte blocks of a CP/M track; returns 1 on success */
dskxfer(dsk, trk, blk, n, buf, wr)
WORD dsk, trk, blk, n, wr;
REG BYTE *buf;
{
        REG WORD b, i, tries;
        REG LONG id;

        b = trk * 16 + blk;
        for (i = 0; i < n; i++, b++, buf += 512) {
                id = b == 0 ? (LONG)BOOTID : 0L;
                for (tries = 0; ; tries++) {
                        if (dsk >= NFLOP) {
                                if (prorw((LONG)wr, pfbase[dsk - NFLOP] +
                                    ((LONG)trk << 4) + blk + i, buf, 0L) == 0)
                                        break;
                        } else if (fdrw((LONG)wr, trksec(b), buf, id) == 0)
                                break;
                        if (tries == 2) return 0;
                }
        }
        return 1;
}

/* a partition of the ProFile: a drive, in the format of a Mac SCSI
   partition of its size (hdadd in src/bios/bios.c): 4K blocks up to 16M,
   8K up to 32M, 16K up to 64M, 1024 directory entries */
pfadd(start, nblk, name)
LONG start, nblk;
REG BYTE *name;
{
        REG struct dpb *p;
        REG struct dph *d;
        REG WORD h, sh, nd;
        REG LONG nb;

        if (ndsk >= NDSK) return;
        nblk &= ~15L;                   /* whole tracks */
        sh = 3;                         /* 4K blocks: 8 of 512 */
        while (sh < 5 && (nblk >> sh) > PMAXB) sh++;
        nb = nblk >> sh;
        if (nb > PMAXB) nb = PMAXB;     /* the first 64M */
        if (nb < 64L) return;           /* too small for anything */
        h = ndsk - NFLOP;
        pfbase[h] = start;
        p = &pfdpb[h];
        p->spt = 64;
        p->bsh = sh + 2;
        p->blm = (1 << (sh + 2)) - 1;
        p->exm = nb > 256L ? (1 << (sh - 2)) - 1 : (1 << (sh - 1)) - 1;
        p->dsm = nb - 1;
        p->drm = PDIR - 1;
        nd = (PDIR / 16) >> sh;         /* directory blocks: 8, 4 or 2 */
        p->al0 = 0xff00 >> nd;
        p->al1 = 0;
        p->cks = 0;
        p->off = 0;
        d = &dphtab[ndsk];
        d->xltp = 0L;
        d->dirbufp = dirbuf;
        d->dpbp = p;
        d->csvp = csvfl;
        d->alvp = alvpf[h];
        cons_out('A' + ndsk);
        prints(": ProFile, ");
        printd((WORD)((nb << sh) >> 1));
        prints("K");
        if (*name) {
                prints(", ");
                for (nd = 0; nd < 16 && name[nd]; nd++)
                        cons_out(name[nd] >= ' ' && name[nd] < 0x7f ? name[nd] : '?');
        }
        prints("\r\n");
        ndsk++;
}

/* the partitions of the ProFile, from the table in its block 0, at the
   cold boot.  No drive, or no table, no partitions. */
BYTE    problk[512];

/* a long at p, which may be at an odd address */
LONG getl(p)
REG BYTE *p;
{
        return ((LONG)(p[0] & 0xff) << 24) | ((LONG)(p[1] & 0xff) << 16) |
            ((LONG)(p[2] & 0xff) << 8) | (LONG)(p[3] & 0xff);
}

pfscan()
{
        REG BYTE *t;
        REG WORD n, i;

        if (prorw(0L, 0L, problk, 0L) != 0) return;
        t = &problk[PTABLE];
        if (t[0] != 'C' || t[1] != 'P' || t[2] != 'M' || t[3] != 'D' ||
            t[4] != 'R' || t[5] != 'V' || t[6] != 'S' || t[7] != '!') return;
        n = ((t[8] & 0xff) << 8) | (t[9] & 0xff);
        t += 12;
        for (i = 0; i < n && i < NPART; i++, t += 24)
                pfadd(getl(t), getl(&t[4]), &t[8]);
}

/* write back the dirty blocks of a track buffer, a run at a time */
flush1(i)
WORD i;
{
        REG WORD ok, b, first, dirty;

        ok = 1;
        dirty = tbdirty[i];
        if (tbval[i] && dirty) {
                b = 0;
                while (b < 16) {
                        if (dirty & (1 << b)) {
                                first = b;
                                while (b < 16 && (dirty & (1 << b))) b++;
                                if (!dskxfer(tbdsk[i], tbtrk[i], first, b - first,
                                    &trkbuf[i][first << 9], 1))
                                        ok = 0;
                        } else b++;
                }
        }
        tbdirty[i] = 0;
        tbval[i] &= ok;
        return ok;
}

flush()
{
        REG WORD ok, i;

        ok = 1;
        for (i = 0; i < NBUF; i++)
                if (!flush1(i)) ok = 0;
        return ok;
}

initdsks()
{
        REG WORD i;

        for (i = 0; i < NBUF; i++)
                tbval[i] = tbdirty[i] = tbage[i] = 0;
        tbclock = 0;
}

/* the clock wrapped: keep the order, restart the counts */
initages()
{
        REG WORD i;

        for (i = 0; i < NBUF; i++) tbage[i] = 0;
        tbclock = 1;
}

/* index of a buffer holding the current track, or -1 */
gettrk()
{
        REG WORD i, lru;

        if (++tbclock == 0x7fff) initages();
        lru = 0;
        for (i = 0; i < NBUF; i++) {
                if (tbval[i] && tbdsk[i] == setdsk && tbtrk[i] == settrk) {
                        tbage[i] = tbclock;
                        return i;
                }
                if (!tbval[i] || tbage[i] < tbage[lru]) lru = i;
        }
        i = lru;
        if (!flush1(i)) return -1;
        tbval[i] = 0;
        if (!dskxfer(setdsk, settrk, 0, 16, trkbuf[i], 0)) return -1;
        tbval[i] = 1;
        tbdsk[i] = setdsk;
        tbtrk[i] = settrk;
        tbage[i] = tbclock;
        return i;
}

read()
{
        REG BYTE *p, *q;
        REG WORD i;

        if ((i = gettrk()) < 0) return 1;
        p = &trkbuf[i][setsec << 7];
        q = setdma;
        i = 128;
        do { *q++ = *p++; } while (--i);
        return 0;
}

write(mode)
WORD mode;
{
        REG BYTE *p, *q;
        REG WORD i, n;

        if ((i = gettrk()) < 0) return 1;
        p = &trkbuf[i][setsec << 7];
        q = setdma;
        n = 128;
        do { *p++ = *q++; } while (--n);
        tbdirty[i] |= 1 << (setsec >> 2);       /* 4 sectors a block */
        if (mode == 1 && !flush1(i)) return 1;  /* directory write */
        return 0;
}

/* SELDSK.  On the first select of a drive (bit 0 of flags clear, as
   after a boot or a ^C) the disk may be a new one: write back and drop
   the drive's track buffers. */
LONG slctdsk(dsk, flags)
WORD dsk, flags;
{
        REG WORD i;

        if (dsk != 0 && (dsk < NFLOP || dsk >= ndsk)) return 0L;
        setdsk = dsk;
        if (!(flags & 1))
                for (i = 0; i < NBUF; i++)
                        if (tbval[i] && tbdsk[i] == dsk) {
                                flush1(i);
                                tbval[i] = 0;
                        }
        return (LONG)&dphtab[dsk];
}

/* BIOS function 52, ours: 1 if there is a disk in drive dsk, 0 if
   not, from what the floppy controller says, which does not touch the
   diskette.  A partition of the ProFile always has its disk. */
LONG dskin(dsk)
WORD dsk;
{
        if (dsk == 0) return (LONG)fdin();
        return (dsk >= NFLOP && dsk < ndsk) ? 1L : 0L;
}

/* BIOS function 51, ours: eject the disk in drive dsk.  What the track
   buffers hold of it is written back first, and forgotten.  Returns 0
   or the controller's error. */
LONG ejectdsk(dsk)
WORD dsk;
{
        REG WORD i;

        if (dsk != 0) return -1L;
        for (i = 0; i < NBUF; i++)
                if (tbval[i] && tbdsk[i] == dsk) {
                        flush1(i);
                        tbval[i] = 0;
                }
        return (LONG)fdcmd(2L);
}

/* the power switch: what the track buffers hold written back, the
   diskette out, and off (lbiosa.s).  If the Lisa is still on, CP/M
   goes on, with all on the disks. */
shutdown()
{
        ejectdsk(0);
        flush();
        poweroff();
}

/************************************************************************/

/* n in decimal */
printd(n)
WORD n;
{
        if (n >= 10) printd(n / 10);
        cons_out('0' + n % 10);
}

prints(s)
REG BYTE *s;
{
        while (*s) cons_out(*s++);
}

/* exception vectors: the BIOS keeps the keyboard's, level 2 */
LONG setxvect(vnum, vval)
WORD vnum;
LONG vval;
{
        REG LONG *p;
        REG LONG old;

        p = (LONG *)((LONG)vnum << 2);
        old = *p;
        if (vnum == 26) return old;
        *p = vval;
        return old;
}

extern LONG cpmend;     /* the end of CP/M's bss (lbiosa.s) */

biosinit()
{
        LONG lo, hi;

        /* the TPA: from the end of CP/M up to the screen, the top 32K
           of memory, whatever the memory there is */
        lo = (cpmend + 0x1ffL) & ~0x1ffL;
        hi = SCRNBASE;
        memtab.count = 1;
        memtab.tpalow = lo;
        memtab.tpalen = hi - lo;

        cfgsys = cpmbase;
        scrn = (BYTE *)(SCRNBASE + (LONG)YOFF * RB);
        clrscr();
        initdsks();
        fdinit();
        prints("CP/M-68K 1.3 for the Lisa 2, cpm68kmac ");
        prints(version);
        prints("\r\nhttps://github.com/ivanizag/cpm68kmac\r\n");
        prints("Memory ");
        printd((WORD)((hi + 0x8000L) >> 10));
        prints("K, TPA ");
        printd((WORD)(memtab.tpalen >> 10));
        prints("K\r\n");
        prints("The Apple key is Control, ESC is Clear or Apple-[\r\n");
        prints("Apple-Shift-1 ejects the diskette\r\n");
        pfscan();
        /* started from the ProFile: on its first drive */
        if (BOOTDVCE != 1 && ndsk > NFLOP) bootdk = NFLOP;
}

/************************************************************************/
/*      BIOS entry, from TRAP #3                                        */
/************************************************************************/

LONG cbios(d0, d1, d2)
REG WORD d0;
REG LONG d1, d2;
{
        switch (d0) {
        case 0:  biosinit(); break;                        /* INIT */
        case 1:  flush(); initdsks(); wboot();             /* WBOOT */
        case 2:  return (LONG)cons_stat();                 /* CONST */
        case 3:  return (LONG)cons_in();                   /* CONIN */
        case 4:  cons_out((WORD)d1); break;                /* CONOUT */
        case 5:  break;                                    /* LIST */
        case 6:  break;                                    /* PUNCH */
        case 7:  return 0x1aL;                             /* READER: ^Z */
        case 8:  settrk = 0; break;                        /* HOME */
        case 9:  return slctdsk((WORD)d1, (WORD)d2);       /* SELDSK */
        case 10: settrk = (WORD)d1; break;                 /* SETTRK */
        case 11: setsec = (WORD)d1; break;                 /* SETSEC */
        case 12: setdma = (BYTE *)d1; break;               /* SETDMA */
        case 13: return (LONG)read();                      /* READ */
        case 14: return (LONG)write((WORD)d1);             /* WRITE */
        case 15: return 0xffL;                             /* LISTST */
        case 16: return d1;                                /* SECTRAN: none */
        case 18: return (LONG)&memtab;                     /* GMRTA */
        case 19: return (LONG)iobyte;                      /* GETIOB */
        case 20: iobyte = (WORD)d1; break;                 /* SETIOB */
        case 21: return flush() ? 0L : 0xffffL;            /* FLUSH */
        case 22: return setxvect((WORD)d1, d2);            /* SETXVECT */
        /* ours, from 50, apart from DRI's */
        case 50: return cfginfo();                         /* settings */
        case 51: return ejectdsk((WORD)d1);                /* eject */
        case 52: return dskin((WORD)d1);                   /* disk in? */
        }
        return 0L;
}
