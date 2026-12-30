# Builds the design with Gowin EDA. Started by: sh fpga/build.sh
open_project nkc_z80.gprj
set_option -top_module nkc_gowin_top
set_option -vhdl_std vhd2008
set_option -verilog_std sysv2017
set_option -output_base_name nkc_z80
# Pins 52-56 (mouse, A0, A3, D1) are SSPI pins as well
set_option -use_sspi_as_gpio 1
run all
