# Disable TCP Checksum on VXLAN

> Legacy VXLAN workaround, untested on 2.4.3. Use only after confirming the relevant symptoms and applicability to your VM network.

TCP offload engine  is a technology used in some network interface cards (NIC) to offload processing of the entire TCP/IP stack to the network controller.

The packet initiator insert a packet checksum before transmiting to the receiver. The receiver validate the checksum before accepting it. If the checksum is wrong, the packet is silently dropped.

In virtual environments, the checksum can be malformed, leading to dropped packets.

This feature can be disabled by setting DISABLE_CHECKSUM_OFFLOAD=true on CSRC pods.

This can be configured with one of following methods:
- Configure the override in the CNEInstance manifest (the main lab example omits it).
- Use following command :

```bash
kubectl set env daemonset/f5-spk-csrc --namespace "$f5_bnk_namespace" DISABLE_CHECKSUM_OFFLOAD=true
```
