/* The patch, linked to run from the erased flash behind the application.
   STUB_AT is given on the command line (tools/build.py). No data, no bss:
   the patch has no RAM of its own. */
ENTRY(_entries)
SECTIONS
{
    . = STUB_AT;
    .text : {
        KEEP(*(.entry))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
        KEEP(*(.record))
    }
    .data : { *(.data .data.*) }
    .bss  : { *(.bss .bss.* COMMON) }
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) *(.ARM.attributes) *(.llvm_addrsig) }
}
