*	RUN80: run a CP/M-80 program under COM, the 8080 emulator (AS68)
*
*	The software disk (tools/mksoft.py) has a copy of this program for
*	each CP/M-80 program on it, named after it, with the name written
*	into name below: ZORK1.68K runs COM ZORK1, so that typing ZORK1
*	starts the game.  The command tail goes along.  COM.68K has to be
*	on the same drive and in the same user area.
*
*	It loads COM.68K itself, with BDOS 59, as the CCP would, and does
*	not chain to it with BDOS 47: a chained command runs in user area 0,
*	whatever area the chain came from.  COM goes above this program, and
*	gets a base page with the tail and the two FCBs the CCP would have
*	made of COM NAME TAIL, as tests with a program that prints its base
*	page showed.  (Labels lp1 and so on: AS68 takes r1 to r15
*	for registers.)
*
	.text
start:	move.l	4(a7),a5	* our base page
*	the tail COM gets: the name, a space and our tail (CP/M-68K tails
*	have no space in front, as CP/M-80 ones do)
	lea	tail+1,a1
	lea	name,a2
	moveq	#7,d0
lp1:	move.b	(a2)+,d1	* the name, up to a space or a NUL
	beq	lp2
	cmp.b	#32,d1
	beq	lp2
	move.b	d1,(a1)+
	dbra	d0,lp1
lp2:	lea	$80(a5),a2	* ours: a count, then the characters
	clr.w	d0
	move.b	(a2)+,d0
	beq	lp4
	move.b	#32,(a1)+
	bra	lp4
lp3:	move.b	(a2)+,(a1)+
lp4:	dbra	d0,lp3
	clr.b	(a1)
	move.l	a1,d0
	sub.l	#tail+1,d0
	move.b	d0,tail
*	open COM.68K and load it above us
	move.l	#comfcb,d1
	moveq	#15,d0		* open
	trap	#2
	cmp.b	#255,d0
	beq	nocom
	move.l	$18(a5),d0	* the end of our bss
	add.l	$1c(a5),d0
	addq.l	#1,d0
	and.l	#$fffffffe,d0
	move.l	d0,lpb+4	* the lowest address for COM
	move.l	4(a5),d0	* the top of the TPA, less room for our stack
	sub.l	#512,d0
	move.l	d0,lpb+8
	move.l	#lpb,d1
	moveq	#59,d0		* program load
	trap	#2
	tst.w	d0
	bne	nocom
	move.l	lpb+12,a4	* COM's base page
*	its tail, and the FCBs of the first two words: NAME and the next
	lea	tail,a2
	lea	$80(a4),a1
	moveq	#127,d0
lp5:	move.b	(a2)+,(a1)+
	dbra	d0,lp5
	moveq	#25,d0		* the current drive, where COM came from:
	trap	#2		* the CCP writes it 1 for A: on, here and
	addq.b	#1,d0		* in FCBs with no drive
	move.b	d0,d7
	move.b	d0,$24(a4)
	lea	tail+1,a0
	lea	$5c(a4),a1
	bsr	parse
	lea	$38(a4),a1
	bsr	parse
	lea	$80(a4),a0	* its DMA address: the tail, as the CCP does
	move.l	a0,d1
	moveq	#26,d0
	trap	#2
	move.l	lpb+16,a7	* its stack
	move.l	a4,-(a7)
	move.l	8(a4),a0	* and go: COM ends with BDOS 0
	jsr	(a0)
	clr.l	d0
	trap	#2
*
nocom:	move.l	#msg,d1		* no COM.68K here
	moveq	#9,d0
	trap	#2
	clr.l	d0
	trap	#2
*
*	parse: the next word at a0 into the FCB at a1: d:NAME.EXT, upper
*	case.  a0 ends past it.  An FCB with no name, if there is no word.
parse:	move.l	a1,a2		* clear it: the drive in d7, name and type
	move.b	d7,(a2)+	* blank
	moveq	#10,d0
lp6:	move.b	#32,(a2)+
	dbra	d0,lp6
	moveq	#23,d0
lp7:	clr.b	(a2)+
	dbra	d0,lp7
lp8:	cmp.b	#32,(a0)	* the spaces before it
	bne	lp9
	addq.l	#1,a0
	bra	lp8
lp9:	tst.b	(a0)
	beq	pdone
	cmp.b	#58,1(a0)	* a drive, d:
	bne	lp10
	move.b	(a0),d0
	sub.b	#64,d0
	move.b	d0,(a1)
	addq.l	#2,a0
lp10:	lea	1(a1),a2	* the name, up to 8
	moveq	#8,d1
	bsr	pword
	cmp.b	#46,(a0)	* a dot: the type, up to 3
	bne	lp11
	addq.l	#1,a0
	lea	9(a1),a2
	moveq	#3,d1
	bsr	pword
lp11:	tst.b	(a0)		* past the rest of the word
	beq	pdone
	cmp.b	#32,(a0)
	beq	pdone
	addq.l	#1,a0
	bra	lp11
pdone:	rts
*
*	pword: up to d1 characters of a word at a0 into a2, stopping at a
*	space, a dot or the end
pword:	move.b	(a0),d0
	beq	pwend
	cmp.b	#32,d0
	beq	pwend
	cmp.b	#46,d0
	beq	pwend
	cmp.b	#97,d0		* lower case to upper
	blt	pw1
	cmp.b	#122,d0
	bgt	pw1
	sub.b	#32,d0
pw1:	addq.l	#1,a0
	tst.w	d1
	beq	pword		* full: skip the rest
	move.b	d0,(a2)+
	subq.w	#1,d1
	bra	pword
pwend:	rts
*
	.data
name:	.dc.b	'@NAME80@'	* mksoft.py writes the name over this
	.dc.b	0
msg:	.dc.b	'RUN80: no COM.68K in this drive and user area',13,10,'$'
	.even
comfcb:	.dc.b	0,'COM     68K'
	.dc.b	0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
*	the load parameter block: the FCB, the lowest and highest address,
*	then the base page and stack BDOS 59 returns, and the flags
lpb:	.dc.l	comfcb,0,0,0,0
	.dc.w	0
*
	.bss
tail:	.ds.b	160
	.end
