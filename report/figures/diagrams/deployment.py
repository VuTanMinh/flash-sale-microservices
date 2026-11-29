"""Figure 5.2, EC2 deployment of the backend and JMeter hosts -> diagrams/ec2-deployment.html."""
import os

import shapes as D
import style as S

C1, C2, C3, C4 = 84, 234, 384, 528     # service columns
BW = 132


def zone(x0, y0, x1, y1, title_svg, fill, stroke, dashed=False):
    dash = ' stroke-dasharray="4,3"' if dashed else ''
    return (f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1"{dash}/>'
            + title_svg)


def build():
    nodes, wires, labels = [], [], []

    def add(item):
        nodes.append(item[0])
        return item[1]

    ssm = add(D.plain(96, 30, 176, 44, ['AWS Systems Manager', 'Run Command, no SSH'], 'external'))
    own = add(D.node(468, 4, 240, 'Owner PC: Terraform 1.16.6', ['plan read-only, apply / destroy'], ['terraform'], kind='external'))
    aws_top = own[3] + 40
    jm = add(D.node(C1, aws_top + 44, 150, 'JMeter host', ['c7i-flex.large', 'JMeter 5.6.3, Java 17', 'no inbound ports'], ['apachejmeter']))
    be_top = jm[3] + 56
    r1 = be_top + 64
    nx = add(D.node(C1, r1, BW, 'Nginx :80', ['only published port'], ['nginx']))
    os_ = add(D.node(C2, r1, BW, 'Order Service', [], ['dotnet'], h=nx[3] - nx[1]))
    pg = add(D.cylinder(C3, r1 - 8, BW, 'PostgreSQL', ['16.14'], ['postgresql']))
    r2 = r1 + 128
    mq = add(D.cylinder(C2, r2 - 8, BW, 'RabbitMQ', ['3.13.7'], ['rabbitmq']))
    is_ = add(D.node(C3, r2, BW + 8, 'Inventory Service', [], ['dotnet'], h=nx[3] - nx[1]))
    rd = add(D.cylinder(C4, r2 - 8, 120, 'Redis', ['7.4.7'], ['redis']))
    r3 = r2 + 128
    pw = add(D.node(C2, r3, BW, 'Process Worker', [], ['dotnet'], h=nx[3] - nx[1]))
    mon = add(D.node(456, r3, 196, 'Prometheus + Grafana', ['internal only'], ['prometheus', 'grafana'], kind='external'))

    def mid(b):
        return (b[1] + b[3]) / 2

    wires.append(D.wire([(nx[2], mid(nx)), (os_[0], mid(nx))]))
    wires.append(D.wire([(os_[2], mid(nx)), (pg[0], mid(nx))]))
    wires.append(D.wire([(C2, os_[3]), (C2, mq[1])]))
    wires.append(D.wire([(mq[2], mid(is_)), (is_[0], mid(is_))]))
    wires.append(D.wire([(is_[2], mid(is_)), (rd[0], mid(is_))]))
    wires.append(D.wire([(C3, is_[1]), (C3, pg[3])]))
    wires.append(D.wire([(C2, mq[3]), (C2, pw[1])]))
    be_bot = mon[3] + 16
    # backend host and the AWS region
    be = zone(8, be_top, 596, be_bot,
              S.logo('docker', 26, be_top + 18) + S.text(42, be_top + 22, 'Backend host: m7i-flex.large, Docker Compose', S.NAME, True)
              + S.text(18, be_top + 42, 'Security group: TCP 80 from the JMeter security group only', S.LABEL, fill=S.MUTED),
              'rgba(31,36,48,0.025)', S.INK)
    aws_title = 'AWS ap-southeast-2: default VPC, one subnet'
    tw = S.width(aws_title, S.NAME, True)
    aws = zone(2, aws_top, 602, be_bot + 10,
               S.logo('amazonec2', 590 - tw - 26, aws_top + 18) + S.text(590, aws_top + 22, aws_title, S.NAME, True, anchor='end'),
               'rgba(31,36,48,0.015)', S.MUTED, dashed=True)
    wires.append(D.wire([(C1, jm[3]), (C1, be_top)]))
    labels.append(D.label(C1 - 10, jm[3] + 30, ['HTTP :80'], anchor='end'))
    labels.append(D.label(C1 + 10, jm[3] + 30, ['private IP'], anchor='start'))
    # outside AWS: commands and provisioning
    wires.append(D.wire([(C1 - 24, ssm[3]), (C1 - 24, jm[1])], dashed=True))
    labels.append(D.label(C1 - 14, ssm[3] + 30, ['commands'], anchor='start'))
    wires.append(D.wire([(168, ssm[3]), (168, be_top)], dashed=True))
    labels.append(D.label(178, ssm[3] + 30, ['commands'], anchor='start'))
    wires.append(D.wire([(470, own[3]), (470, aws_top)], dashed=True))
    labels.append(D.label(480, own[3] + 24, ['provisions'], anchor='start'))
    leg, _ = D.legend([('call', 'request or database / broker connection'), ('msg', 'control: commands, provisioning')], 8, be_bot + 40)
    body = '\n'.join([aws, be] + wires + labels + nodes + [leg])
    return body, 604, be_bot + 52


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ec2-deployment.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'ec2-deployment', 'EC2 deployment of the backend and JMeter hosts',
        'Owner PC and Systems Manager outside AWS; the JMeter host and the Docker Compose backend host in one subnet, with the services and their connections.',
        w, h, body))
    print(out, w, h)
