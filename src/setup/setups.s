*	SETUP.68K start-up and system call glue (AS68)
	.text
	.globl	_main,_bdos,_bios
start:	move.l	4(a7),-(a7)	* the base page
	jsr	_main
	addq.l	#4,a7
	clr.l	d0		* BDOS 0: back to the CCP
	trap	#2
*	bdos(func, param): longs
_bdos:	move.l	4(a7),d0
	move.l	8(a7),d1
	trap	#2
	rts
*	bios(func, d1, d2): longs
_bios:	move.l	4(a7),d0
	move.l	8(a7),d1
	move.l	12(a7),d2
	trap	#3
	rts
	.end
