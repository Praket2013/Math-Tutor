// Draw a small three-segment right-angle marker at the shared vertex.
path rightanglemark(pair first, pair vertex, pair last, real s=8)
{
    real size = 0.03 * s;
    pair firstSide = vertex + size * unit(first - vertex);
    pair lastSide = vertex + size * unit(last - vertex);
    return firstSide--(firstSide + lastSide - vertex)--lastSide;
}

// Place evenly spaced tick marks along a path using distances measured by arc length.
picture pathticks(path target, int count=1, real position=0.5,
                  real spacing=6, real s=8, pen p=currentpen)
{
    picture marks;
    real length = arclength(target);
    if (count <= 0 || length <= 0) return marks;

    real halfMark = 0.015 * s;
    real gap = 0.03 * spacing;

    for (int i = 0; i < count; ++i)
    {
        real distance = position * length + (i - (count - 1) / 2) * gap;
        if (distance < 0 || distance > length) continue;

        real time = arctime(target, distance);
        pair center = point(target, time);
        pair normal = rotate(90) * unit(dir(target, time));
        draw(marks, (center - halfMark * normal)--(center + halfMark * normal), p);
    }

    return marks;
}

// Mark the smaller angle between two rays, adding concentric arcs for multiple marks.
void MarkAngle(pair first, pair vertex, pair last, int count=1,
               pen markPen=currentpen)
{
    real firstAngle = degrees(first - vertex);
    real lastAngle = degrees(last - vertex);
    real sweep = (lastAngle - firstAngle + 360) % 360;
    if (sweep > 180)
    {
        firstAngle = lastAngle;
        sweep = 360 - sweep;
    }

    real radius = 0.15 * min(abs(first - vertex), abs(last - vertex));
    for (int i = 0; i < count; ++i)
    {
        draw(arc(vertex, radius + 0.06 * i, firstAngle, firstAngle + sweep), markPen);
    }
}
