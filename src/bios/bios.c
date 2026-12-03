/*
 *      bios.c -- CP/M-68K 1.3 BIOS for the Macintosh Plus
 *
 *      Written for the DRI Alcyon C compiler: K&R C, int is 16 bits,
 *      external names are significant to 7 characters.
 *
 *      The Mac ROM stays alive underneath: its interrupt handlers, its
 *      low memory globals and its system heap.  Disks go through the ROM
 *      .Sony driver, the keyboard through the ROM Event Manager.  The
 *      console is drawn straight into the screen buffer.
 */

#define LONG    long
#define WORD    short
#define BYTE    char
#define UBYTE   unsigned char
#define REG     register

/* Mac low memory globals */
#define SCRNBASE (*(LONG *)0x824L)
#define SYSZONE  (*(LONG *)0x2a6L)

/* asm glue in biosa.s */
extern WORD macread(), macwrit(), macctl(), macstat();
extern WORD osevent(), osavail(), flushev(), initevs();
extern WORD sccin(), sccist(), sccost();

/* the serial ports, as sccinit() and friends in biosa.s take them */
#define PRINTER 0L      /* LIST: the printer port, with handshake */
#define MODEM   2L      /* PUNCH and READER: the modem port */
extern LONG cpmbase;
extern BYTE font[];
/* the settings SETUP changes, kept in the data of CP/M on the boot
   tracks (keys.s, made by tools/mkkeys.py) */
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
/*      Console: 80x24 cells 6 pixels wide, centred on the 512x342      */
/*      screen, with a subset of VT52 escapes.                          */
/************************************************************************/

#define COLS    80
#define ROWS    24
extern WORD fonth;      /* glyph rows in the font table (font.s) */
extern WORD cellh;      /* cell height: fonth plus spacing lines */
#define FH      fonth
#define CH      cellh
#define XOFF    16      /* (512 - 80*6) / 2 */
#define YOFF    ((342 - ROWS * CH) / 2)
#define RB      64      /* screen row bytes */

BYTE    *scrn;          /* top left of the text area */
WORD    crow, ccol;     /* cursor */
WORD    escst;          /* escape sequence state */
WORD    escrow;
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
        REG BYTE *g;
        REG WORD i, sh;
        REG LONG mask;
        WORD x;

        c &= 0xff;              /* ISO 8859-1: no glyphs for $80-$9F */
        if (c < 32 || (c > 126 && c < 160)) c = 127;
        g = &font[(c < 128 ? c - 32 : c - 64) * FH];
        x = XOFF + col * 6;
        sh = 26 - (x & 15);
        mask = ~(0x3fL << sh);
        p = celladr(x, row * CH);
        for (i = 0; i < FH; i++) {
                *p = (*p & mask) |
                    (((LONG)((*g++ >> 2) & 0x3f) << sh) ^ (fill & ~mask));
                p += RB / 4;
        }
        for (; i < CH; i++) {   /* the spacing lines */
                *p = (*p & mask) | (fill & ~mask);
                p += RB / 4;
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

        x = XOFF + col * 6;
        bits = 0x3fL << (26 - (x & 15));
        p = celladr(x, row * CH);
        for (i = 0; i < CH; i++) {
                *p ^= bits;
                p += RB / 4;
        }
}

/* clear whole text rows [from, to) */
clrrows(from, to)
WORD from, to;
{
        REG LONG *p;
        REG WORD n;

        p = (LONG *)(scrn + (LONG)from * CH * RB);
        n = (to - from) * (CH * RB / 4);
        while (n-- > 0) *p++ = fill;
        corners();
}

/* black rounded corners on the white background, as the Mac desktop */
BYTE crnr[] = { 5, 3, 2, 1, 1 };        /* black pixels, from the edge */

corners()
{
        REG BYTE *t, *b;
        REG WORD i, n;

        if (fill) return;
        t = (BYTE *)SCRNBASE;
        b = t + 341 * RB;
        for (i = 0; i < 5; i++) {
                n = crnr[i];
                t[0] |= (0xff00 >> n);
                t[RB - 1] |= (1 << n) - 1;
                b[0] |= (0xff00 >> n);
                b[RB - 1] |= (1 << n) - 1;
                t += RB;
                b -= RB;
        }
}

clreol()
{
        REG WORD c;

        for (c = ccol; c < COLS; c++) drawch(' ', crow, c);
}

scroll()
{
        REG LONG *p, *q;
        REG WORD n;

        p = (LONG *)scrn;
        q = (LONG *)(scrn + CH * RB);
        n = (ROWS - 1) * (CH * RB / 4);
        while (n-- > 0) *p++ = *q++;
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
        n = 342 * RB / 4;
        while (n-- > 0) *p++ = fill;
        corners();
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
                }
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
        case 7:  break;                         /* BEL */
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
/*      Keyboard, through the ROM Event Manager.  Key1Trans/Key2Trans   */
/*      (keys.s) only make the ROM post the key; the character comes    */
/*      from the raw key code and modifiers in the event record and the */
/*      layout table kbd[] (made by tools/mkkeys.py, changed by SETUP). */
/*      The Plus has no Control key: Command is Control, and so is      */
/*      Option in the US layout.  Characters are ISO 8859-1.            */
/************************************************************************/

#define KEYMASK 0x28L   /* keyDown | autoKey */
#define CMDKEY  0x0100
#define SHIFTKEY 0x0200
#define CAPSKEY 0x0400
#define OPTKEY  0x0800

/* the layout table, see tools/mkkeys.py */
#define KFLAGS  8
#define KPLAIN  16
#define KSHIFT  144
#define KOPT    272
#define KOPTSH  400
#define KCTL    528
#define KACCENT 656
#define KCOMP   660

WORD evrec[8];          /* EventRecord */
WORD kpend = -1;        /* a character to give before reading a key */
WORD kdead;             /* the dead key pressed last, $80-$83, or 0 */

/* Command-Shift-1 and Command-Shift-2 eject the disk in drive A or B, as
   on the Mac.  The key codes of 1 and 2 are the same on every Plus
   keyboard.  ejkey returns 1 if the key event in evrec is one of them,
   which never gives a character, and ejects on the key going down (not
   on its repeats). */
#define KEY1    0x12
#define KEY2    0x13
LONG ejectdsk();

ejkey()
{
        REG WORD k;

        if ((evrec[7] & (CMDKEY | SHIFTKEY)) != (CMDKEY | SHIFTKEY)) return 0;
        k = (evrec[2] >> 8) & 0x7f;
        if (k != KEY1 && k != KEY2) return 0;
        if (evrec[0] == 3) ejectdsk(k - KEY1);  /* keyDown */
        return 1;
}

/* a key is waiting, unless it is an eject, which is taken out of the
   queue here: the BDOS would read it and then wait for a real one */
cons_stat()
{
        if (kpend >= 0) return 0xff;
        while (osavail(KEYMASK, evrec) == 0) {
                if (!ejkey()) return 0xff;
                osevent(KEYMASK, evrec);
        }
        return 0;
}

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
                c = kbd[(m & SHIFTKEY ? KSHIFT : KPLAIN) + k] & 0xff;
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
                while (osevent(KEYMASK, evrec) != 0)
                        ;
                invcell(crow, ccol);
                if (ejkey()) continue;
                /* message: key code in bits 8-15 */
                c = xlate((evrec[2] >> 8) & 0x7f, evrec[7]);
                if (c < 0) continue;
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
/*      Disks: the internal and external floppy drives, 800K, through   */
/*      the ROM .Sony driver.  A CP/M track is 16 blocks of 512 bytes,  */
/*      64 sectors of 128; tracks 0-7 hold the boot blocks and CP/M.    */
/************************************************************************/

#define NDSK    2
#define SONY    (-5)    /* .Sony driver refnum */
#define TRKSHFT 13      /* 8192 bytes per track */
#define TRKSZ   8192L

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
struct dpb dpb800 =     {  64,  4, 15,  0,  0, 367, 127, 0xc0,  0, 32,  8 };

BYTE    dirbuf[128];
BYTE    csv0[32], csv1[32];
BYTE    alv0[48], alv1[48];

struct dph dphtab[NDSK] = {
        { 0L, {0, 0, 0}, dirbuf, &dpb800, csv0, alv0 },
        { 0L, {0, 0, 0}, dirbuf, &dpb800, csv1, alv1 },
};

WORD    setdsk, settrk, setsec;
BYTE    *setdma;

/* track buffers, the least recently used one is reused */
#define NBUF    4
BYTE    trkbuf[NBUF][8192];
WORD    tbval[NBUF], tbdsk[NBUF], tbtrk[NBUF];
WORD    tbdirty[NBUF];  /* one bit per dirty 512-byte block */
WORD    tbage[NBUF];    /* last use, from tbclock */
WORD    tbclock;

/* Device Manager ParamBlockRec, ioParam variant.  Alcyon C aligns longs
   on words, as the Mac does, so the offsets match. */
struct iopb {
        LONG    qlink;          /*  0 */
        WORD    qtype;          /*  4 */
        WORD    iotrap;         /*  6 */
        LONG    cmdaddr;        /*  8 */
        LONG    complet;        /* 12 */
        WORD    result;         /* 16 */
        LONG    nameptr;        /* 18 */
        WORD    vrefnum;        /* 22 drive number for the .Sony driver */
        WORD    refnum;         /* 24 */
        WORD    cscode;         /* 26 ioVersNum/ioPermssn, or csCode */
        LONG    misc;           /* 28 */
        LONG    buffer;         /* 32 */
        LONG    reqcnt;         /* 36 */
        LONG    actcnt;         /* 40 */
        WORD    posmode;        /* 44 */
        LONG    posoff;         /* 46 */
} pb;

clrpb()
{
        REG WORD *p;
        REG WORD i;

        p = (WORD *)&pb;
        for (i = 0; i < sizeof(pb) / 2; i++) *p++ = 0;
}

/* read or write n 512-byte blocks of a CP/M track; returns 1 on success */
dskxfer(dsk, trk, blk, n, buf, wr)
WORD dsk, trk, blk, n, wr;
BYTE *buf;
{
        clrpb();
        pb.vrefnum = dsk + 1;
        pb.refnum = SONY;
        pb.buffer = (LONG)buf;
        pb.reqcnt = (LONG)n << 9;
        pb.posmode = 1; /* fsFromStart */
        pb.posoff = ((LONG)trk << TRKSHFT) + ((LONG)blk << 9);
        return (wr ? macwrit(&pb) : macread(&pb)) == 0;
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

/* the clock wrapped: keep the order, restart the counts */
initages()
{
        REG WORD i;

        for (i = 0; i < NBUF; i++) tbage[i] = 0;
        tbclock = 1;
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
   the drive's track buffers, and read its block 0.  The .Sony driver
   learns whether a disk is single or double sided from the first
   sector it reads, and until then takes it as single sided: a first
   read further in starts on the wrong track.  The Finder's mount does
   that read on a Mac; here nobody mounts.  Block 0 is in the same
   place on both formats.  A failure is left for the reads to report. */
BYTE    prime[512];

LONG slctdsk(dsk, flags)
WORD dsk, flags;
{
        REG WORD i;

        if (dsk < 0 || dsk >= NDSK) return 0L;
        setdsk = dsk;
        if (!(flags & 1)) {
                for (i = 0; i < NBUF; i++)
                        if (tbval[i] && tbdsk[i] == dsk) {
                                flush1(i);
                                tbval[i] = 0;
                        }
                dskxfer(dsk, 0, 0, 1, prime, 0);
        }
        return (LONG)&dphtab[dsk];
}

/* BIOS function 51, ours: eject the disk in drive dsk, for EJECT.  What
   the track buffers hold of it is written back first, and forgotten.
   Returns 0 or the Mac error. */
LONG ejectdsk(dsk)
WORD dsk;
{
        REG WORD i;

        if (dsk < 0 || dsk >= NDSK) return -1L;
        for (i = 0; i < NBUF; i++)
                if (tbval[i] && tbdsk[i] == dsk) {
                        flush1(i);
                        tbval[i] = 0;
                }
        clrpb();
        pb.vrefnum = dsk + 1;
        pb.refnum = SONY;
        pb.cscode = 7;          /* ejectCode */
        return (LONG)macctl(&pb);
}

/* BIOS function 52, ours: 1 if there is a disk in drive dsk, 0 if not,
   from the driver's drive status, which does not touch the disk */
LONG dskin(dsk)
WORD dsk;
{
        REG LONG r;

        if (dsk < 0 || dsk >= NDSK) return 0L;
        clrpb();
        pb.vrefnum = dsk + 1;
        pb.refnum = SONY;
        pb.cscode = 8;          /* drvStsCode */
        if (macstat(&pb) != 0) return 0L;
        /* diskInPlace, the byte at 31: 1 or 2 a disk, 0 none, negative
           while one is being ejected */
        r = pb.misc & 0xffL;
        if (r >= 1L && r <= 127L) return 1L;
        return 0L;
}

/************************************************************************/
/*      Exception vectors.  The Mac ROM keeps the A-line trap and the   */
/*      interrupt autovectors: nobody else may take them.               */
/************************************************************************/

LONG setxvect(vnum, vval)
WORD vnum;
LONG vval;
{
        REG LONG *p;
        REG LONG old;

        p = (LONG *)((LONG)vnum << 2);
        old = *p;
        if (vnum == 10 || (vnum >= 24 && vnum <= 31)) return old;
        *p = vval;
        return old;
}

/************************************************************************/

biosinit()
{
        LONG lo;
        REG WORD i;

        /* the TPA: from the end of the Mac system heap up to CP/M,
           less 4K for the supervisor stack the boot loader set there */
        lo = *(LONG *)SYSZONE;  /* bkLim of the system zone */
        lo = (lo + 0x3ffL) & ~0x1ffL;
        memtab.count = 1;
        memtab.tpalow = lo;
        memtab.tpalen = (cpmbase - 0x1000L) - lo;

        cfgsys = cpmbase;
        sccinit(PRINTER);
        sccinit(MODEM);
        initevs(30L);   /* the Event Manager queue */
        flushev(0x0000ffffL);
        scrn = (BYTE *)(SCRNBASE + YOFF * RB);
        clrscr();
        initdsks();
        prints("CP/M-68K 1.3 for the Macintosh Plus https://github.com/ivanizag/cpm68kmac\r\n");
        prints("Keyboard ");
        for (i = 0; i < 8 && kbd[i]; i++) cons_out(kbd[i]);
        prints(BLACKBG ? ", black background" : ", white background");
        prints(" (SETUP to change)\r\n");
        prints("ESC is the Clear key of the keypad, or Command-[\r\n");
        prints("EJECT, or Command-Shift-1 or 2, ejects a disk\r\n");
}

prints(s)
REG BYTE *s;
{
        while (*s) cons_out(*s++);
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
        case 5:  sccout(PRINTER, d1 & 0xffL, 1L); break;   /* LIST */
        case 6:  sccout(MODEM, d1 & 0xffL, 0L); break;     /* PUNCH */
        case 7:  return (LONG)sccin(MODEM) & 0xffL;        /* READER */
        case 8:  settrk = 0; break;                        /* HOME */
        case 9:  return slctdsk((WORD)d1, (WORD)d2);       /* SELDSK */
        case 10: settrk = (WORD)d1; break;                 /* SETTRK */
        case 11: setsec = (WORD)d1; break;                 /* SETSEC */
        case 12: setdma = (BYTE *)d1; break;               /* SETDMA */
        case 13: return (LONG)read();                      /* READ */
        case 14: return (LONG)write((WORD)d1);             /* WRITE */
        case 15: return sccost(PRINTER, 1L) ? 0xffL : 0L;  /* LISTST */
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
