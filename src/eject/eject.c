/************************************************************************/
/*      EJECT: eject the disk in a drive                                */
/*                                                                      */
/*      EJECT       ejects the disk in the current drive                */
/*      EJECT B:    ejects the disk in drive B                          */
/*                                                                      */
/*      BIOS function 51 (ours) writes back what the BIOS holds of the  */
/*      disk and ejects it.  When the drive is the current one, CP/M    */
/*      reads its directory as soon as this program ends, so it waits   */
/*      for another disk, asking BIOS function 52 (ours) whether there  */
/*      is one.  Then BDOS 13 makes CP/M take the new disk as a new     */
/*      one.  Linked with setups.s, SETUP's start-up.  Alcyon C.        */
/************************************************************************/

#define LONG    long
#define WORD    short
#define BYTE    char
#define REG     register

extern LONG bios(), bdos();

pstr(s)                         /* a string, with BDOS 2 */
REG BYTE *s;
{
        while (*s) bdos(2L, (LONG)*s++);
}

main(bp)
BYTE *bp;
{
        REG BYTE *t;
        REG WORD n, d, cur;
        REG LONG r;
        BYTE drv[3];

        cur = (WORD)bdos(25L, 0L) & 0xff;       /* the current drive */
        d = cur;
        t = bp + 0x81;                          /* the command tail */
        n = bp[0x80] & 0xff;
        while (n > 0 && *t == ' ') { t++; n--; }
        if (n > 0) {
                d = *t - 'A';
                if (d < 0 || d > 1 || (n > 1 && t[1] != ':')) {
                        pstr("EJECT [A: or B:] ejects the disk in a drive\r\n");
                        return;
                }
        }
        drv[0] = 'A' + d;
        drv[1] = ':';
        drv[2] = 0;

        if (!bios(52L, (LONG)d, 0L)) {
                pstr("There is no disk in ");
                pstr(drv);
                pstr("\r\n");
                return;
        }
        r = bios(51L, (LONG)d, 0L);
        if (r != 0L) {
                pstr("The disk in ");
                pstr(drv);
                pstr(" could not be ejected\r\n");
                return;
        }
        if (d == cur) {
                pstr("Insert a CP/M disk in ");
                pstr(drv);
                pstr(", or turn the computer off\r\n");
                while (!bios(52L, (LONG)d, 0L))
                        ;
        }
        bdos(13L, 0L);                          /* reset the disk system */
        bdos(14L, (LONG)cur);                   /* and stay where we were */
}
