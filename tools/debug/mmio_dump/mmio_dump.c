// SPDX-License-Identifier: GPL-2.0
/*
 * Dump a small MMIO window through debugfs, for measurement only.
 *
 * Written to inspect the RPMh stats block at 0xc3f0000 (0x400 bytes), which
 * the vendor device tree describes as "qcom,rpmh-stats-v4" while the mainline
 * qcom_stats driver only understands the older layout. Reading the raw words
 * before and after a suspend shows which offsets actually carry counters.
 *
 * Address and size are module parameters, so the same build can look at other
 * windows:
 *
 *   insmod mmio_dump.ko base=0xc3f0000 size=0x400
 *
 * Nothing is written to the window. A window whose power domain is off will
 * fault on read; use one that is already claimed by a driver.
 */
#include <linux/debugfs.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/seq_file.h>

static unsigned long base_addr = 0xc3f0000;
static unsigned int window_size = 0x400;

module_param_named(base, base_addr, ulong, 0444);
MODULE_PARM_DESC(base, "physical address of the window to dump");
module_param_named(size, window_size, uint, 0444);
MODULE_PARM_DESC(size, "window size in bytes");

static void __iomem *base;
static struct dentry *entry;

static int mmio_dump_show(struct seq_file *s, void *unused)
{
	unsigned int off;

	seq_printf(s, "window %#lx, %u bytes\n", base_addr, window_size);
	seq_printf(s, "%10s  %10s\n", "offset", "value");
	for (off = 0; off < window_size; off += 4)
		seq_printf(s, "%#10x  %#10x\n", off, readl_relaxed(base + off));

	return 0;
}
DEFINE_SHOW_ATTRIBUTE(mmio_dump);

static int __init mmio_dump_init(void)
{
	if (window_size == 0 || !IS_ALIGNED(window_size, 4))
		return -EINVAL;

	base = ioremap(base_addr, window_size);
	if (!base)
		return -ENOMEM;

	entry = debugfs_create_file("mmio_dump", 0444, NULL, NULL,
				    &mmio_dump_fops);
	if (IS_ERR(entry)) {
		iounmap(base);
		return PTR_ERR(entry);
	}

	pr_info("mmio_dump: mapped %#lx (%u bytes), read /sys/kernel/debug/mmio_dump\n",
		base_addr, window_size);
	return 0;
}

static void __exit mmio_dump_exit(void)
{
	debugfs_remove(entry);
	iounmap(base);
}

module_init(mmio_dump_init);
module_exit(mmio_dump_exit);

MODULE_DESCRIPTION("Dump an MMIO window through debugfs (measurement only)");
MODULE_LICENSE("GPL");
