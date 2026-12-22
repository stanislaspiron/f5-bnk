# Annotate Internal-facing interfaces

> Legacy egress example, untested on 2.4.3. The node annotation and Felix changes are topology-specific and are not required steps for the Host install. Only consider them after checking the targeted egress configuration and CNI.

In this lab, TMM networks are configured with following componants:

|            | Internal     | External    |
|------------|--------------|-------------|
| node 1     | 10.245.1.251 |             |
| node 2     | 10.245.1.252 |             |
| node 3     | 10.245.1.253 |             |
| tmm pod 1  | 10.245.1.81  | 10.245.2.81 |
| tmm pod 2  | 10.245.1.82  | 10.245.2.82 |
| tmm pod 3  | 10.245.1.83  | 10.245.2.83 |


Use the following command to annotate the node (execute this for every nodes in the cluster):
```bash
for (( i=1; i<=${nodes[length]}; i++ )); do
  kubectl annotate node ${nodes[${i}:name]} k8s.ovn.org/node-primary-ifaddr='{"ipv4":"'${nodes[${i}:int_ip]}'"}'
done
```
*This IP address must match Internal node IP*

Verify the node annotation.
```bash
kubectl get nodes -o yaml | grep node-primary-ifaddr
```

Update Felix Configuration to allow VXLAN ingress in Calico from Internal TMM self IPs

```bash
kubectl patch felixconfiguration default --type='merge' -p='{"spec": {"externalNodesList": ["'${tmm[1:int_ip]}'","'${tmm[2:int_ip]}'","'${tmm[3:int_ip]}'"]}}'
```

Verify Felix Configuration

```bash
kubectl get felixconfiguration default -o json | jq -r '.spec.externalNodesList'
```
[Back to BNK installation](README.md)
