---
title: "Treap 与红黑树：从旋转到删除的完整实现"
date: "2026-12-05"
description: "整合 Treap、红黑树插入与删除原理、完整 C++ 实现和验证方法的平衡树讲义。"
tags:
  - Treap
  - 红黑树
  - 数据结构
  - C++
featured: false
draft: false
---

# 从“会旋转”到“真懂”：Treap 与红黑树的实现

> 示例语言：C++17  
> 约定：本文实现的是“不允许重复键的集合”。

平衡树最容易把人劝退的地方，是代码里突然出现的一串旋转、变色和父子指针修改。可是如果只看代码，很容易变成背模板：知道这里要左旋，却说不清为什么要左旋；知道红黑树删除时要想兄弟是不是红色，却不知道这些情况在修复什么问题。

这篇文章换一种讲法。先把 Treap 和红黑树共同要解决的问题说清楚，再分别解释两种实现的结构、操作和代码。重点不是把每种情况都背下来，而是看懂每个分支在恢复哪一条性质。

## 目录

1. [普通二叉搜索树为什么会变慢](#1-普通二叉搜索树为什么会变慢)
2. [旋转：平衡树最基本的动作](#2-旋转平衡树最基本的动作)
3. [Treap：用随机优先级维持平衡](#3-treap用随机优先级维持平衡)
4. [红黑树：用颜色约束维持平衡](#4-红黑树用颜色约束维持平衡)
5. [两者的比较与选择](#5-两者的比较与选择)
6. [如何验证自己的实现](#6-如何验证自己的实现)
7. [常见问题](#7-常见问题)

## 1. 普通二叉搜索树为什么会变慢

二叉搜索树，以下简称 BST，要求对每个结点 `u` 满足：

```text
对 left(u) 中的任意结点 x：key(x) < key(u)
对 right(u) 中的任意结点 y：key(y) > key(u)
```

这保证了中序遍历会按从小到大输出所有键。查找时，只要比较当前键和目标键，就能排除一整棵子树。

问题在于，BST 的查找代价只取决于树的高度 `h`：

```text
查找时间 = O(h)
```

如果每次都能把区间大致分成两半，就有 `h = O(log n)`；可是如果按 `1, 2, 3, ..., n` 的顺序插入，所有结点会串成一条链。此时 `h = n - 1`，查找又退化成了 `O(n)`。

> 平衡树追求的不是“左右两边结点数永远一样”，而是“树高始终被控制在 `O(log n)` 附近”。形状允许有差异，操作代价必须有上限。

Treap 和红黑树走了两条不同的路：

- Treap 给每个结点再加一个随机优先级，用随机性换取简单实现和期望平衡。
- 红黑树给结点涂红或黑，用一组局部颜色规则保证最坏情况下的树高。

## 2. 旋转：平衡树最基本的动作

旋转会改变父子关系，但不会改变中序遍历，因此不会破坏 BST 的键大小关系。

以左旋为例，`x` 有一个右孩子 `y`：

```text
       x                  y
      / \                / \
     A   y    左旋       x   C
        / \   ---->     / \
       B   C           A   B
```

不管旋转前还是旋转后，中序结果都是：

```text
A, x, B, y, C
```

所以左旋只是把 `y` 提上来、把 `x` 压下去，没有打乱顺序。右旋完全对称。

实现旋转时，最容易出错的是父指针。可以固定检查四件事：

1. 被移动的中间子树 `B` 是否换了父亲。
2. 新根 `y` 是否接到了原来的祖父上。
3. 原来的祖父应当把哪一边指向 `y`。
4. `x` 和 `y` 之间的父子关系是否双向更新。

下面的 C++ 函数会反复用到这套动作。

## 3. Treap：用随机优先级维持平衡

### 3.1 一句话理解 Treap

Treap 可以看成两个单词拼在一起：

```text
Tree + Heap = Treap
```

每个结点同时满足两套规则。

按键看，它是一棵 BST：

```text
左子树键 < 当前键 < 右子树键
```

按随机优先级看，它是一个堆。本文采用最大堆，即父结点的优先级严格大于孩子：

```text
priority(parent) > priority(child)
```

例如：

```text
              key=50
              prio=93
             /       \
        key=20      key=70
        prio=81     prio=68
        /    \      /     \
      10      30   60      90
     77      55    62      40
```

横向看键，顺序满足 BST；纵向看优先级，越往上数值越大，满足最大堆。

### 3.2 为什么随机数能带来平衡

如果把所有优先级从小到大排序，得到的结点顺序就是 Treap 中从上往下的“生成顺序”。因此，Treap 的形状和按随机顺序插入一棵普通 BST 得到的形状具有相同的分布。

随机插入时，很难连续出现“都比当前结点大”或“都比当前结点小”的极端顺序，所以树通常不会退化成链。更具体地说，若优先级独立、均匀随机，Treap 的期望高度为 `E[h] = O(log n)`。

这里有两个关键词不能丢：

- **期望**：平均意义上很快，单次仍可能碰到一棵较高的树。
- **最坏**：如果随机数出现极端排列，Treap 仍可能退化成 `O(n)`。

所以，Treap 的复杂度不是“保证”`O(log n)`，而是：

```text
期望时间 = O(log n)
最坏时间 = O(n)
```

### 3.3 用 split 和 merge 实现

Treap 可以用旋转维护，也可以采用更清爽的 FHQ Treap 写法：

- `split(t, key)`：把树 `t` 拆成两棵，左树所有键 `< key`，右树所有键 `>= key`。
- `merge(a, b)`：要求 `a` 中所有键都小于 `b` 中所有键，按优先级把两棵树接起来。

插入键 `x` 时：

```text
原树
  |
split(root, x)
  |
  +---- A: 键 < x
  |
  +---- B: 键 >= x

merge(A, 新结点) 后再与 B merge
```

删除键 `x` 时：

```text
原树
  |
split(root, x)                 得到 A: < x，B: >= x
  |
splitLe(B, x)                  得到 M: <= x，C: > x
  |
若 M 非空，删掉 M，再 merge(A, C)
```

如果没有重复键，`M` 要么为空，要么只包含键 `x`。

`merge(a, b)` 的关键选择只有一个：谁的优先级更高，谁就当根。

```text
若 a.priority > b.priority：
    a 当根，a 的右子树继续和 b 合并
否则：
    b 当根，a 继续和 b 的左子树合并
```

这很像合并两组“已经排好队的积木”：先放优先级最高的一块，然后递归处理剩余部分。

### 3.4 Treap 完整代码

下面的版本支持：

- 插入、删除、查找；
- 查询一个键的排名；
- 查询第 `k` 小；
- 维护子树大小；
- 中序遍历和结构自检。

```cpp
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <vector>

class Treap {
    struct Node {
        long long key;
        std::uint64_t priority;
        int size;
        Node* left;
        Node* right;

        Node(long long k, std::uint64_t p)
            : key(k), priority(p), size(1), left(nullptr), right(nullptr) {}
    };

    Node* root = nullptr;
    std::uint64_t seed = 0x123456789abcdef0ULL;

    static int size(Node* t) {
        return t ? t->size : 0;
    }

    static void pull(Node* t) {
        if (t) t->size = 1 + size(t->left) + size(t->right);
    }

    // SplitMix64：产生彼此独立的伪随机优先级。
    std::uint64_t nextRandom() {
        seed += 0x9e3779b97f4a7c15ULL;
        std::uint64_t z = seed;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }

    // a: key < x, b: key >= x
    static void split(Node* t, long long key, Node*& a, Node*& b) {
        if (!t) {
            a = b = nullptr;
        } else if (t->key < key) {
            a = t;
            split(t->right, key, a->right, b);
            pull(a);
        } else {
            b = t;
            split(t->left, key, a, b->left);
            pull(b);
        }
    }

    // a: key <= x, b: key > x
    static void splitLe(Node* t, long long key, Node*& a, Node*& b) {
        if (!t) {
            a = b = nullptr;
        } else if (t->key <= key) {
            a = t;
            splitLe(t->right, key, a->right, b);
            pull(a);
        } else {
            b = t;
            splitLe(t->left, key, a, b->left);
            pull(b);
        }
    }

    static Node* merge(Node* a, Node* b) {
        if (!a) return b;
        if (!b) return a;
        if (a->priority > b->priority) {
            a->right = merge(a->right, b);
            pull(a);
            return a;
        }
        b->left = merge(a, b->left);
        pull(b);
        return b;
    }

    static bool contains(Node* t, long long key) {
        while (t) {
            if (key == t->key) return true;
            t = key < t->key ? t->left : t->right;
        }
        return false;
    }

    static int countLess(Node* t, long long key) {
        int ans = 0;
        while (t) {
            if (t->key >= key) {
                t = t->left;
            } else {
                ans += size(t->left) + 1;
                t = t->right;
            }
        }
        return ans;
    }

    static long long kth(Node* t, int k) {
        while (t) {
            int leftSize = size(t->left);
            if (k == leftSize + 1) return t->key;
            if (k <= leftSize) {
                t = t->left;
            } else {
                k -= leftSize + 1;
                t = t->right;
            }
        }
        throw std::out_of_range("k is outside [1, size]");
    }

    static void destroy(Node* t) {
        if (!t) return;
        destroy(t->left);
        destroy(t->right);
        delete t;
    }

public:
    Treap() = default;
    Treap(const Treap&) = delete;
    Treap& operator=(const Treap&) = delete;
    ~Treap() { destroy(root); }

    bool insert(long long key) {
        if (contains(root, key)) return false;
        Node *a, *b;
        split(root, key, a, b);
        root = merge(merge(a, new Node(key, nextRandom())), b);
        return true;
    }

    bool erase(long long key) {
        Node *a, *b, *mid, *c;
        split(root, key, a, b);
        splitLe(b, key, mid, c);
        if (!mid) {
            root = merge(a, c);
            return false;
        }
        destroy(mid);
        root = merge(a, c);
        return true;
    }

    bool contains(long long key) const {
        return contains(root, key);
    }

    // 返回“小于 key 的元素个数 + 1”；
    // 若 key 不存在，就是插入它后应得到的名次。
    int rank(long long key) const {
        return countLess(root, key) + 1;
    }

    int size() const {
        return size(root);
    }

    long long kth(int k) const {
        return kth(root, k);
    }

    void inorder(std::vector<long long>& out) const {
        std::vector<Node*> stack;
        Node* cur = root;
        while (cur || !stack.empty()) {
            while (cur) {
                stack.push_back(cur);
                cur = cur->left;
            }
            cur = stack.back();
            stack.pop_back();
            out.push_back(cur->key);
            cur = cur->right;
        }
    }

    bool check() const {
        std::vector<long long> values;
        inorder(values);
        return values.size() == static_cast<std::size_t>(size(root))
               && std::adjacent_find(values.begin(), values.end()) == values.end();
    }
};
```

### 3.5 Treap 容易踩的坑

1. **重复生成随机数**  
   一个结点插入后，优先级应该固定。若每次比较都重新随机，堆性质会被破坏。

2. **把随机种子固定成同一个值**  
   固定种子方便复现实验，但没有打乱不同数据集之间的关系。实际使用时可以由系统时间、地址随机化或其他非键相关来源初始化一次。

3. **删除时用 `key + 1`**  
   如果键可能是 `INT64_MAX`，`key + 1` 会溢出。本文改用 `splitLe`，按“小于等于”拆分，避免这个问题。

4. **忘记更新 `size`**  
   `split`、`merge` 修改孩子后必须立刻 `pull`。否则 `rank` 和 `kth` 会读到旧值。

5. **把期望复杂度说成最坏复杂度**  
   Treap 的随机性降低退化概率，但没有消灭最坏情况。

## 4. 红黑树：用颜色约束维持平衡

### 4.1 五条规则

红黑树是一棵 BST，另外满足以下性质：

1. 每个结点非红即黑。
2. 根结点是黑色。
3. 所有空指针看成黑色的叶结点。
4. 红结点的两个孩子必须是黑色，也就是不能出现“红红相邻”。
5. 从任一结点出发，到它所有空叶结点的路径上，黑色结点数量相同。

第 5 条中的黑色结点数量称为该结点的**黑高**，记作 `bh(u)`。

红结点的意义可以这样理解：它像一个“临时增高”的格子，不增加黑高，但必须由黑色结点隔开。于是每条根到叶的路径不会短得离谱，也不会红得太密。

### 4.2 为什么树高一定是 `O(log n)`

设根的黑高为 `h_b`。由于红结点不能连续出现，任何一条根到空叶的路径，红结点最多和黑结点一样多，所以：

```text
h <= 2 * h_b
```

另一方面，黑高为 `h_b` 的红黑树至少包含 `2^(h_b) - 1` 个内部结点。于是：

```text
n >= 2^(h_b) - 1
h_b <= log2(n + 1)
```

合起来得到：

```text
h <= 2 * log2(n + 1) = O(log n)
```

因此红黑树不是“通常平衡”，而是通过颜色不变式给出了最坏情况下的高度上界。

### 4.3 插入：先染红，再修复

普通 BST 插入时，新结点一定落在最下面。把新结点先染成红色，有两个好处：

- 所有路径的黑高都没有改变；
- 只可能破坏“红结点不能有红孩子”这一条规则。

如果新结点的父亲是黑色，插入结束。如果父亲是红色，则祖父一定是黑色。根据叔叔的颜色，分成三类。

设当前出问题的结点是 `z`，父亲是 `p`，叔叔是 `u`，祖父是 `g`。

#### 情况 1：叔叔是红色

```text
       g(黑)                 g(红)
      /    \               /    \
   p(红)   u(红)  --->  p(黑)   u(黑)
   /                    /
 z(红)                z(红)
```

把父亲和叔叔染黑，把祖父染红。原来经过这三条分支的黑结点数量不变，但问题可能转移到了祖父身上，于是令 `z = g` 继续向上检查。

#### 情况 2：叔叔是黑色，且 `z` 与父亲形成“折线”

```text
       g(黑)
      /    \
   p(红)   u(黑)
      \
      z(红)
```

先在父亲处旋转，使 `p`、`z`、`g` 排成一条直线：

```text
       g(黑)
      /    \
   z(红)   u(黑)
   /
 p(红)
```

此时问题变成下一种情况。

#### 情况 3：叔叔是黑色，三者形成直线

把父亲染黑、祖父染红，再旋转祖父：

```text
       g(黑)                p(黑)
      /    \               /    \
   p(红)   u(黑)  --->   z(红)  g(红)
   /                              \
 z(红)                            u(黑)
```

旋转后，红色冲突消失，而且各条路径的黑结点数量保持不变。

左右完全对称。写代码时不必把六种情况分别死记，只需记住：

```text
叔叔红       -> 父叔变黑，祖父变红，继续向上
叔叔黑折线   -> 先旋转父亲，变成直线
叔叔黑直线   -> 父黑、祖父红，旋转祖父
```

最后无条件把根染黑。即使根原本已经是黑色，这一步也没有副作用。


> 本文整合工作区中的主讲义与红黑树删除专题，保留 Treap 和红黑树的完整实现代码。

### 4.4 删除详解：从“双重黑”到四种修复


这份讲义专门讲红黑树的删除。阅读前最好已经知道：

- 二叉搜索树怎样查找和删除；
- 左旋、右旋怎样改变父子关系；
- 红黑树的五条性质，尤其是“不能红红相邻”和“黑高相等”。


#### 先记住一句话

红黑树删除可以分成两个阶段：

```text
第一阶段：像普通 BST 一样删除结点
第二阶段：如果删掉的是黑色，就修复“少了一层黑”
```

插入像是“多塞进来一个红结点”，只要处理红红冲突；删除则可能真正拿走一个黑结点，因此会破坏更根本的黑高平衡。

#### 1. 为什么删除红结点通常不用修复

黑高只统计路径上的黑色结点。把红色结点换成它的孩子，不会减少路径上的黑色结点数量，所以只要 BST 结构仍然正确，红黑树的其他性质通常也能保持。

真正麻烦的是删掉黑色结点：

```text
删除前，经过被删结点的路径：
    黑结点 + 其他黑结点

删除后：
    只剩其他黑结点
```

于是这条路径比其他路径少了一层黑。

为了描述这种状态，教材常用“双重黑”这个词：

```text
某条路径暂时缺少一个黑色结点  ->  这条路径上有“双重黑”
```

注意，双重黑是一个概念，不是第三种颜色。代码里不要真的增加一个 `DOUBLE_BLACK` 枚举；我们只需要记住：

```text
当前结点 x 所在路径少了一层黑
```

修复这件事，本质上就是把这个“缺一层黑”的状态：

1. 原地消掉；
2. 转移到父亲；
3. 向树根传递；
4. 到达根后统一消除。

#### 2. 第一阶段：把结点从 BST 中移除

设要删除的结点叫 `z`。普通 BST 删除有三种结构情况。

##### 2.1 `z` 没有左孩子

用 `z` 的右孩子接替 `z`：

```text
        parent                 parent
          |                      |
          z                      x
           \
            x
```

这里的 `x` 可以是真实结点，也可以是空指针。

##### 2.2 `z` 没有右孩子

用 `z` 的左孩子接替 `z`：

```text
        parent                 parent
          |                      |
          z                      x
         /
        x
```

##### 2.3 `z` 有两个孩子

不能直接把某一个孩子提上来，否则会丢掉另一棵子树。标准做法是用右子树的最小结点 `y` 作为后继：

```text
删除前：
             z
            / \
         left  right
                /
               y        y 是 right 中键最小的结点
                \
                 x      x 是 y 的右孩子，可能为空

删除后：
             y
            / \
         left  right
                /
               ...
```

`y` 是 `z` 的中序后继。它接替 `z` 的位置，并继承 `z` 原来的颜色。

这里有一个很容易弄错的地方：

> 当 `z` 有两个孩子时，真正离开原位置的是后继 `y`，不一定是 `z`。

因此，判断“是否删掉了一个黑色结点”时，要看 `y` 原来的颜色，而不是只看 `z` 的颜色。

#### 3. 为什么代码要记录 `removedColor`

先看最关键的两行逻辑：

```cpp
Node* y = z;
bool removedColor = y->red;
```

一开始假设真正离开位置的是 `z`。如果 `z` 有两个孩子，就把 `y` 改成后继：

```cpp
y = minimum(z->right);
removedColor = y->red;
```

在把 `y` 放到 `z` 的位置之后，再让它继承 `z` 的颜色：

```cpp
y->red = z->red;
```

这两件事必须分开理解：

- `removedColor` 记录的是“原位置缺掉的那一层是什么颜色”；
- `y->red = z->red` 保证接替后的黑高尽量保持不变。

如果 `removedColor` 是红色，不需要修复。

如果 `removedColor` 是黑色，就需要调用 `deleteFix`。

#### 4. 第二阶段：`x` 和 `parent` 分别表示什么

修复函数只看两个东西：

```text
x       = 接替被删位置的结点，也可能是 nullptr
parent  = x 当前所在位置的父亲
```

为什么要单独传 `parent`？

因为 `x` 可能为空。空指针没有办法保存父指针。假设删掉的是红色父亲的唯一黑色孩子：

```text
修复前：
        p
       /
      x        x 可能是 nullptr
```

如果只传一个空指针进去，程序就不知道这个空缺原来连在谁下面。因此必须同时传：

```text
(x, parent)
```

这就是本文代码中 `deleteFix(Node* x, Node* parent)` 的来源。

#### 5. 四种修复情况

下面先假设：

```text
x 是 parent 的左孩子
```

也就是说，缺失的黑色在父亲左边，兄弟在父亲右边。另一边只是左右镜像。

记兄弟为 `w`：

```cpp
Node* w = parent->right;
```

修复的顺序不是随意的。代码先看兄弟颜色，再看兄弟孩子的颜色，一共有四种核心情况。

##### 5.1 情况一：兄弟是红色

```text
          P(B)
         /    \
      x(DB)    w(R)
               /   \
          inner(B)  outer(B)
```

因为 `w` 是红色，它的两个孩子一定是黑色。

处理动作：

1. `w` 变黑；
2. `parent` 变红；
3. 对 `parent` 左旋；
4. 新的兄弟变成原来的 `inner`，所以重新令 `w = parent->right`。

结果：

```text
          w(B)
         /    \
      P(R)    outer(B)
      /  \
  x(DB) inner(B)
```

现在 `x` 的兄弟一定是黑色，问题转化为后面的情况。

这一情况只调整形状，不直接消除双重黑。

##### 5.2 情况二：兄弟是黑色，两个孩子也都是黑色

```text
          P
         / \
      x(DB) w(B)
            /   \
         left   right
         (黑)    (黑)
```

这里的孩子也可以是空指针，因为空叶也视为黑色。

处理动作：

1. 把兄弟 `w` 染红；
2. 令 `x = parent`；
3. 令 `parent = x->parent`，继续向上检查。

结果：

```text
          P
         / \
      x(DB) w(R)
```

为什么这样做？

原来“经过 `x` 的路径”少一层黑。把兄弟染红后，“经过兄弟的路径”也少一层黑。两边重新一致，但父亲对应的整个子树比外面少一层黑。

所以双重黑就从 `x` 转移到了 `parent`。

接下来会发生两种情况：

- `parent` 原本是红色：循环结束后把它染黑，恰好补回一层黑；
- `parent` 原本是黑色：双重黑继续向树根移动。

##### 5.3 情况三：兄弟是黑色，只有内侧孩子是红色

“内侧孩子”指靠近 `x` 的那一个。因为 `x` 在左边，所以兄弟 `w` 的左孩子 `inner` 是内侧孩子。

```text
          P
         / \
      x(DB) w(B)
            /   \
        inner(R) outer(B)
```

现在外侧孩子是黑色，不能直接进入最终修复。先在兄弟处右旋，把红色孩子转到外侧。

处理动作：

1. `inner` 染黑；
2. `w` 染红；
3. 对 `w` 右旋；
4. 新兄弟变成原来的 `inner`。

结果：

```text
          P
         / \
      x(DB) inner(B)
                \
                w(R)
                  \
                 outer(B)
```

此时新兄弟是黑色，而且它的外侧孩子 `w` 是红色，于是变成情况四。

这一步只是把“红在内侧”转成“红在外侧”，本身不消除双重黑。

##### 5.4 情况四：兄弟是黑色，外侧孩子是红色

```text
          P(C)
         /    \
      x(DB)   w(B)
              /   \
          inner   outer(R)
```

这里的 `C` 表示 `parent` 可能是红色，也可能是黑色。

处理动作：

1. `w` 继承 `parent` 原来的颜色；
2. `parent` 染黑；
3. 外侧孩子 `outer` 染黑；
4. 对 `parent` 左旋；
5. 修复完成，停止循环。

结果：

```text
          w(C)
         /    \
      P(B)   outer(B)
      /  \
  x(DB) inner
```

这是唯一能直接结束修复的情况。

直观理解：

- `P` 变成黑色，给 `x` 这一侧补上缺少的黑；
- `outer` 也变黑，避免旋转后两侧黑高不平衡；
- `w` 接替 `P` 原来的颜色，使子树上方的黑高保持不变。

如果 `inner` 原来是红色，旋转后它会成为黑色 `P` 的右孩子，也不会形成红红相邻。

#### 6. 四种情况怎样互相转化

可以把修复流程记成下面这张图：

```text
兄弟红
  |
  | 旋转父亲
  v
兄弟变成黑色
  |
  +---- 兄弟两个孩子都黑 ---------> 兄弟染红，向父亲传递
  |
  +---- 只有内侧孩子红 -----------> 旋转兄弟
  |                                  |
  |                                  v
  +---- 外侧孩子红 ---------------- 最终旋转父亲，结束
```

更具体地说：

| 情况 | 是否旋转 | 下一步 |
|---|---|---|
| 兄弟红 | 旋转父亲一次 | 转为兄弟为黑色的情况 |
| 兄弟黑，两孩子都黑 | 不旋转 | 把双重黑传给父亲 |
| 兄弟黑，只有内侧孩子红 | 旋转兄弟一次 | 转为外侧孩子红 |
| 兄弟黑，外侧孩子红 | 旋转父亲一次 | 直接结束 |

删除修复最多旋转三次：

```text
情况一 -> 情况三 -> 情况四
```

如果直接遇到情况二或情况四，旋转次数会更少。

#### 7. 右边缺失时怎么办

上面的图只画了 `x` 在左边的情况。右边完全镜像：

```text
x 在左边：
    兄弟 = parent->right
    左旋 = rotateLeft(parent)
    内侧 = w->left
    外侧 = w->right

x 在右边：
    兄弟 = parent->left
    右旋 = rotateRight(parent)
    内侧 = w->right
    外侧 = w->left
```

不要把它当成另一套规则。只需要把：

```text
left  <-> right
左旋  <-> 右旋
```

全部交换即可。

#### 8. 完整删除代码

下面的代码与上篇讲义保持一致。这里省略了构造函数、插入、旋转和析构，只保留删除所需部分。

##### 8.1 最基本的替换

```cpp
void transplant(Node* u, Node* v) {
    // 用 v 替换 u 在父亲中的位置。
    if (!u->parent) {
        root = v;
    } else if (u == u->parent->left) {
        u->parent->left = v;
    } else {
        u->parent->right = v;
    }

    if (v) v->parent = u->parent;
}

static Node* minimum(Node* x) {
    while (x->left) x = x->left;
    return x;
}
```

##### 8.2 修复函数

```cpp
static bool isRed(Node* x) {
    return x && x->red;
}

void deleteFix(Node* x, Node* parent) {
    // x 可以是空指针，parent 始终表示 x 所在位置的父亲。
    while (x != root && !isRed(x)) {
        if (!parent) break;

        if (x == parent->left) {
            Node* w = parent->right;

            // 防御性处理。正常红黑树中，真正的双重黑
            // 通常能保证存在兄弟；保留它可避免空指针崩溃。
            if (!w) {
                x = parent;
                parent = x->parent;
                continue;
            }

            // 情况一：兄弟是红色。
            if (w->red) {
                w->red = false;
                parent->red = true;
                rotateLeft(parent);
                w = parent->right;
            }

            // 情况二：兄弟是黑色，两个孩子都黑。
            if (!isRed(w->left) && !isRed(w->right)) {
                w->red = true;
                x = parent;
                parent = x->parent;
            } else {
                // 情况三：只有内侧孩子红。
                if (!isRed(w->right)) {
                    if (w->left) w->left->red = false;
                    w->red = true;
                    rotateRight(w);
                    w = parent->right;
                }

                // 情况四：外侧孩子红，最终修复。
                w->red = parent->red;
                parent->red = false;
                if (w->right) w->right->red = false;
                rotateLeft(parent);
                x = root;
                parent = nullptr;
            }
        } else {
            // 右边缺失，与左边完全镜像。
            Node* w = parent->left;

            if (!w) {
                x = parent;
                parent = x->parent;
                continue;
            }

            if (w->red) {
                w->red = false;
                parent->red = true;
                rotateRight(parent);
                w = parent->left;
            }

            if (!isRed(w->left) && !isRed(w->right)) {
                w->red = true;
                x = parent;
                parent = x->parent;
            } else {
                if (!isRed(w->left)) {
                    if (w->right) w->right->red = false;
                    w->red = true;
                    rotateLeft(w);
                    w = parent->left;
                }

                w->red = parent->red;
                parent->red = false;
                if (w->left) w->left->red = false;
                rotateRight(parent);
                x = root;
                parent = nullptr;
            }
        }
    }

    // x 是红色时，把它染黑就能补上缺少的一层黑。
    // 如果 x 已经到达根，也统一保证根为黑色。
    if (x) x->red = false;
}
```

##### 8.3 删除入口

```cpp
bool erase(long long key) {
    // 先找到待删除的结点 z。
    Node* z = root;
    while (z && z->key != key) {
        z = key < z->key ? z->left : z->right;
    }
    if (!z) return false;

    Node* y = z;
    bool removedColor = y->red;

    Node* x = nullptr;
    Node* xParent = nullptr;

    if (!z->left) {
        // z 最多只有右孩子。
        x = z->right;
        xParent = z->parent;
        transplant(z, z->right);
    } else if (!z->right) {
        // z 最多只有左孩子。
        x = z->left;
        xParent = z->parent;
        transplant(z, z->left);
    } else {
        // z 有两个孩子，用中序后继 y 替换 z。
        y = minimum(z->right);
        removedColor = y->red;
        x = y->right;

        if (y->parent == z) {
            // y 直接是 z 的右孩子。
            xParent = y;
            if (x) x->parent = y;
        } else {
            // y 在 z 右子树的更深处。
            // 必须在 transplant 之前保存 y 原来的父亲。
            xParent = y->parent;
            transplant(y, y->right);
            y->right = z->right;
            y->right->parent = y;
        }

        transplant(z, y);
        y->left = z->left;
        y->left->parent = y;
        y->red = z->red;
    }

    // 只有真正移走黑色结点时才需要修复。
    if (!removedColor) deleteFix(x, xParent);

    // 双重黑可能一路传递到根，最后统一保证根为黑色。
    if (root) root->red = false;

    // 修复已经完成，现在可以释放原来的 z。
    delete z;
    return true;
}
```

#### 9. 删除入口逐行拆解

最值得单独解释的是“有两个孩子”的分支。

##### 9.1 `xParent` 为什么在替换前保存

当后继 `y` 不在 `z` 的直接右孩子位置时：

```cpp
xParent = y->parent;
transplant(y, y->right);
```

这里的 `xParent` 是 `y` 离开后，空缺位置所属的父亲。

如果先调用 `transplant`，`y` 的父子指针会发生变化，再从中读取原来的父亲就可能出错。

##### 9.2 为什么 `y->right` 先接上去：让 `y` 接替 `z`

后继 `y` 可能还有右子树。先把 `y` 从原位置摘掉：

```text
       oldParent
          |
          y
           \
            x

变成：

       oldParent
          |
          x
```

再把 `y` 放到 `z` 的位置：

```text
          y
         / \
      z.left z.right
```

最后补上父指针和颜色：

```cpp
transplant(z, y);
y->left = z->left;
y->left->parent = y;
y->red = z->red;
```

##### 9.3 为什么 `y->parent == z` 要单独判断

如果后继正好是 `z` 的右孩子，那么 `y` 的右子树本来就在正确位置，不需要先把 `y` 摘走。

但此时后面修复的双重黑位置是 `y` 的右孩子，也就是 `x`，所以：

```cpp
xParent = y;
```

如果还要走“先摘走 `y`”的流程，就可能对父子关系重复修改。

##### 9.4 为什么最后才删除 `z`

修复函数可能会读取 `x` 和 `parent` 的指针。如果提前执行：

```cpp
delete z;
```

而某个指针仍然指向 `z`，修复阶段就会访问已释放内存。

安全的顺序是：

```text
结构替换完成
  -> 修复颜色和黑高
  -> 根保证为黑色
  -> 最后 delete z
```

#### 10. 一个实际例子：把双重黑传给红色父亲

下面是一棵合法的红黑树，`B` 表示黑，`R` 表示红：

```text
            20(B)
           /     \
        10(R)    30(B)
        /   \    /    \
      5(B) 15(B)25(R)40(R)
```

删除黑色叶子 `5`。

删除后，`x` 是 `10` 的左空孩子，`parent` 是 `10`，兄弟是 `15`。

兄弟 `15` 是黑色，且它的两个孩子都是空叶，按规则都算黑色，因此进入情况二：

```text
10(R)
 / \
NIL 15(B)
```

把兄弟 `15` 染红，双重黑转移到红色父亲 `10`：

```text
10(双重黑)
 /      \
NIL     15(R)
```

循环继续检查时发现 `x = 10` 是红色，于是退出循环，并把 `10` 染黑：

```text
            20(B)
           /     \
        10(B)    30(B)
           \     /    \
          15(R)25(R)40(R)
```

删除完成。这个例子说明了情况二最重要的一句话：

> 先让兄弟也少一层黑，再把“缺少一层黑”的要求交给父亲处理。

#### 11. 为什么删除修复一定正确

逐种情况看，修复遵守同一个原则：

```text
除 x 位置外，所有受影响路径的黑高保持一致；
x 上概念性的“额外黑”会被消掉、上移或结束。
```

##### 情况一

旋转和反色只是把红色兄弟变成黑色兄弟。所有路径的黑色数量不变，双重黑仍然留在 `x` 上。

##### 情况二

兄弟变红后，兄弟一侧也少一层黑，因此双重黑不再只属于 `x` 一侧，而是转移到父亲。若父亲变红后再染黑，恰好补回缺少的一层黑。

##### 情况三

旋转兄弟只是改变红孩子所在的位置。各路径的黑高不变，但为情况四准备好了“外侧孩子是红色”的形状。

##### 情况四

最终旋转把红色外侧孩子移到新的外侧位置，同时让父亲变黑。原来缺失的黑色被补上，且不会制造新的红红冲突。

如果情况二不断向上传递，最终会遇到：

- 一个红色父亲，染黑后结束；
- 或者根结点，循环退出后把根保持为黑色。

因此循环一定能终止。

#### 12. 复杂度

查找被删除结点需要沿树下降：

```text
O(log n)
```

删除修复最多沿树向上走一趟，染色操作是：

```text
O(log n)
```

旋转次数是常数级，最多三次。

所以删除总复杂度是：

```text
O(log n) + O(log n) + O(1) = O(log n)
```

这与 Treap 的“期望复杂度”不同。红黑树的高度有确定性上界，因此删除是保证的最坏 O(log n)。

#### 13. 自测时最值得检查什么

随机测试不能只检查“某次查找能不能找到”。建议同时检查结构。

##### 13.1 中序序列严格递增

删除后进行遍历，结果必须没有重复、没有逆序，并且与 `std::set` 的内容相同。

##### 13.2 红黑树五条性质

至少有下面几个检查：

```cpp
static bool isRed(Node* x) {
    return x && x->red;
}

static bool validate(Node* t, Node* parent, int& blackHeight) {
    if (!t) {
        blackHeight = 1;  // 把空叶也当成一层黑色边界
        return true;
    }

    if (t->parent != parent) return false;
    if (t->red && (isRed(t->left) || isRed(t->right))) return false;

    int leftBlack, rightBlack;
    if (!validate(t->left, t, leftBlack)) return false;
    if (!validate(t->right, t, rightBlack)) return false;
    if (leftBlack != rightBlack) return false;

    blackHeight = leftBlack + (t->red ? 0 : 1);
    return true;
}
```

根节点还要单独检查是否为黑色。

##### 13.3 用 `std::set` 对拍

推荐随机执行：

```text
65% 插入
35% 删除
```

每次操作都与 `std::set` 比较返回值，并定期检查中序序列和红黑树结构。

重点覆盖这些情况：

1. 删除不存在的键；
2. 删除红色叶子；
3. 删除黑色叶子；
4. 删除只有一个孩子的结点；
5. 删除有两个孩子、后继是右孩子的情况；
6. 删除有两个孩子、后继在深处的结点；
7. 连续删除直到树为空；
8. 清空后重新插入。

#### 14. 自己写代码时最常见的错误

##### 错误一：把 `double black` 真的存进了结点

不需要第三种颜色。`x` 和 `parent` 已经足够表示当前修复状态。

##### 错误二：只记录 `z` 的颜色

当 `z` 有两个孩子时，真正离开原位置的是后继 `y`。应当记录 `y` 原来的颜色。

##### 错误三：忘记保存 `xParent`

`x` 可能为空，不能从 `x->parent` 读父亲。必须在替换前或替换时保存好。

##### 错误四：在 `transplant` 前读取已经变化的父指针

尤其是后继 `y` 不在 `z` 直接右侧时，要先保存 `y->parent`。

##### 错误五：旋转后没有重新取兄弟

情况一和情况三旋转后，父亲的孩子关系已经改变。必须重新写：

```cpp
w = parent->right;
```

或右分支对应的：

```cpp
w = parent->left;
```

##### 错误六：修复结束前就把 `z` 删除

修复仍可能通过父子指针访问相关结点。结构稳定、颜色修复完成后再释放 `z`。

##### 错误七：左右分支只写一边

红黑树删除的代码看起来很长，但另一半只是镜像。写完左分支后，逐项检查：

```text
left / right
rotateLeft / rotateRight
内侧 / 外侧
```

#### 15. 最后用一句话记住删除

```text
删除红色：通常直接结束。
删除黑色：留下双重黑。

兄弟红：先转成兄弟黑。
兄弟黑、孩子都黑：把双重黑交给父亲。
兄弟黑、只有内侧红：先转到外侧。
兄弟黑、外侧红：最后旋转父亲，结束。
```

真正的难点不是背四个情况，而是每做一步都问自己：

1. 当前哪条路径少了一层黑？
2. 这次旋转让哪些路径换了位置？
3. 染色后，两边黑高是否仍然相等？
4. 双重黑现在是消失了、转移了，还是仍然留在原处？

能回答这四个问题，红黑树删除就不再是一串难以记忆的分支。


### 4.5 红黑树完整代码

下面的实现用空指针表示叶结点，同时维护父指针。它支持插入、删除、中序遍历和结构检查。

```cpp
#include <vector>

class RedBlackTree {
public:
    struct Node {
        long long key;
        bool red;
        Node* left;
        Node* right;
        Node* parent;

        explicit Node(long long k, bool isRed = true)
            : key(k),
              red(isRed),
              left(nullptr),
              right(nullptr),
              parent(nullptr) {}
    };

private:
    Node* root = nullptr;

    static bool isRed(Node* x) {
        return x && x->red;
    }

    void rotateLeft(Node* x) {
        Node* y = x->right;

        x->right = y->left;
        if (y->left) y->left->parent = x;

        y->parent = x->parent;
        if (!x->parent) {
            root = y;
        } else if (x == x->parent->left) {
            x->parent->left = y;
        } else {
            x->parent->right = y;
        }

        y->left = x;
        x->parent = y;
    }

    void rotateRight(Node* x) {
        Node* y = x->left;

        x->left = y->right;
        if (y->right) y->right->parent = x;

        y->parent = x->parent;
        if (!x->parent) {
            root = y;
        } else if (x == x->parent->right) {
            x->parent->right = y;
        } else {
            x->parent->left = y;
        }

        y->right = x;
        x->parent = y;
    }

    void insertFix(Node* z) {
        while (z->parent && z->parent->red) {
            Node* p = z->parent;
            Node* g = p->parent;

            if (p == g->left) {
                Node* uncle = g->right;

                if (isRed(uncle)) {
                    p->red = false;
                    uncle->red = false;
                    g->red = true;
                    z = g;
                } else {
                    if (z == p->right) {
                        z = p;
                        rotateLeft(z);
                        p = z->parent;
                    }
                    p->red = false;
                    g->red = true;
                    rotateRight(g);
                }
            } else {
                Node* uncle = g->left;

                if (isRed(uncle)) {
                    p->red = false;
                    uncle->red = false;
                    g->red = true;
                    z = g;
                } else {
                    if (z == p->left) {
                        z = p;
                        rotateRight(z);
                        p = z->parent;
                    }
                    p->red = false;
                    g->red = true;
                    rotateLeft(g);
                }
            }
        }
        root->red = false;
    }

    void transplant(Node* u, Node* v) {
        if (!u->parent) {
            root = v;
        } else if (u == u->parent->left) {
            u->parent->left = v;
        } else {
            u->parent->right = v;
        }
        if (v) v->parent = u->parent;
    }

    static Node* minimum(Node* x) {
        while (x->left) x = x->left;
        return x;
    }

    // x 可以是空指针，所以还要显式传入 parent。
    void deleteFix(Node* x, Node* parent) {
        while (x != root && !isRed(x)) {
            if (!parent) break;

            if (x == parent->left) {
                Node* w = parent->right;

                if (!w) {
                    x = parent;
                    parent = x->parent;
                    continue;
                }

                if (w->red) {
                    w->red = false;
                    parent->red = true;
                    rotateLeft(parent);
                    w = parent->right;
                }

                if (!isRed(w->left) && !isRed(w->right)) {
                    w->red = true;
                    x = parent;
                    parent = x->parent;
                } else {
                    if (!isRed(w->right)) {
                        if (w->left) w->left->red = false;
                        w->red = true;
                        rotateRight(w);
                        w = parent->right;
                    }

                    w->red = parent->red;
                    parent->red = false;
                    if (w->right) w->right->red = false;
                    rotateLeft(parent);

                    x = root;
                    parent = nullptr;
                }
            } else {
                Node* w = parent->left;

                if (!w) {
                    x = parent;
                    parent = x->parent;
                    continue;
                }

                if (w->red) {
                    w->red = false;
                    parent->red = true;
                    rotateRight(parent);
                    w = parent->left;
                }

                if (!isRed(w->left) && !isRed(w->right)) {
                    w->red = true;
                    x = parent;
                    parent = x->parent;
                } else {
                    if (!isRed(w->left)) {
                        if (w->right) w->right->red = false;
                        w->red = true;
                        rotateLeft(w);
                        w = parent->left;
                    }

                    w->red = parent->red;
                    parent->red = false;
                    if (w->left) w->left->red = false;
                    rotateRight(parent);

                    x = root;
                    parent = nullptr;
                }
            }
        }
        if (x) x->red = false;
    }

    static void destroy(Node* t) {
        if (!t) return;
        destroy(t->left);
        destroy(t->right);
        delete t;
    }

    // 返回值 true 表示子树合法，blackHeight 表示该子树的黑高。
    static bool validate(Node* t, Node* parent, int& blackHeight) {
        if (!t) {
            blackHeight = 1;
            return true;
        }

        if (t->parent != parent) return false;
        if (t->red && (isRed(t->left) || isRed(t->right))) return false;

        int leftBlack, rightBlack;
        if (!validate(t->left, t, leftBlack)) return false;
        if (!validate(t->right, t, rightBlack)) return false;
        if (leftBlack != rightBlack) return false;

        blackHeight = leftBlack + (t->red ? 0 : 1);
        return true;
    }

public:
    RedBlackTree() = default;
    RedBlackTree(const RedBlackTree&) = delete;
    RedBlackTree& operator=(const RedBlackTree&) = delete;
    ~RedBlackTree() { destroy(root); }

    bool insert(long long key) {
        Node* parent = nullptr;
        Node* cur = root;

        while (cur) {
            parent = cur;
            if (key == cur->key) return false;
            cur = key < cur->key ? cur->left : cur->right;
        }

        Node* z = new Node(key);
        z->parent = parent;
        if (!parent) {
            root = z;
        } else if (key < parent->key) {
            parent->left = z;
        } else {
            parent->right = z;
        }

        insertFix(z);
        return true;
    }

    bool erase(long long key) {
        Node* z = root;
        while (z && z->key != key) {
            z = key < z->key ? z->left : z->right;
        }
        if (!z) return false;

        Node* y = z;
        bool removedColor = y->red;
        Node* x = nullptr;
        Node* xParent = nullptr;

        if (!z->left) {
            x = z->right;
            xParent = z->parent;
            transplant(z, z->right);
        } else if (!z->right) {
            x = z->left;
            xParent = z->parent;
            transplant(z, z->left);
        } else {
            y = minimum(z->right);
            removedColor = y->red;
            x = y->right;

            if (y->parent == z) {
                xParent = y;
                if (x) x->parent = y;
            } else {
                xParent = y->parent;
                transplant(y, y->right);
                y->right = z->right;
                y->right->parent = y;
            }

            transplant(z, y);
            y->left = z->left;
            y->left->parent = y;
            y->red = z->red;
        }

        if (!removedColor) deleteFix(x, xParent);
        if (root) root->red = false;
        delete z;
        return true;
    }

    bool check() {
        if (!root) return true;
        if (root->red) return false;
        int blackHeight;
        return validate(root, nullptr, blackHeight);
    }

    void inorder(std::vector<long long>& out) const {
        std::vector<Node*> stack;
        Node* cur = root;
        while (cur || !stack.empty()) {
            while (cur) {
                stack.push_back(cur);
                cur = cur->left;
            }
            cur = stack.back();
            stack.pop_back();
            out.push_back(cur->key);
            cur = cur->right;
        }
    }
};
```

### 4.6 红黑树代码里最绕的三个点

#### 为什么删除时要记录“移走结点的颜色”

当 `z` 有两个孩子时，真正从原位置移走的是后继 `y`。因此要记录 `y` 原来的颜色，而不是只看 `z` 的颜色。若移走的是黑色结点，某几条路径才会少一层黑。

#### 为什么 `deleteFix` 需要 `parent`

缺失的子树可能恰好为空。空指针无法告诉我们“它的父亲是谁”，所以需要把父亲一起传进去。这是自己实现红黑树时非常常见的错误。

#### 为什么修复结束后还要把根染黑

删除过程中，双重黑可能一直传递到根。把根染黑相当于消去根上的额外黑色。这样做不会破坏黑高，也更省事。

## 5. 两者的比较与选择

| 比较项 | Treap | 红黑树 |
|---|---|---|
| 主要工具 | 随机优先级 | 颜色与旋转 |
| BST 形状 | 由优先级决定 | 由颜色不变式约束 |
| 最坏树高 | `O(n)` | `O(log n)` |
| 期望树高 | `O(log n)` | `O(log n)` |
| 单次操作期望时间 | `O(log n)` | `O(log n)` |
| 单次操作最坏时间 | `O(n)` | `O(log n)` |
| 实现难度 | 较简单 | 删除修复较复杂 |
| 随机性 | 需要 | 不需要 |
| 适合场景 | 算法竞赛、原型、可持久化结构、区间拆分 | 标准库式稳定容器、实时系统、需要最坏情况保证的场合 |

学习或比赛时，Treap 往往更划算：代码短，`split/merge` 还能自然支持按排名拆分、区间翻转、可持久化等扩展。

工程里若需要一个稳定的有序容器，通常直接使用标准库的 `std::map`、`std::set`。它们常见的底层结构就是红黑树。自己实现红黑树更适合学习受约束的平衡策略，或者确实需要修改内部结构的特殊场景。

## 6. 如何验证自己的实现

“能跑一组样例”远不能说明平衡树写对了。可以按下面四层检查。

### 6.1 检查顺序

对两种树都做中序遍历，结果必须严格递增，且与有序集合完全一致。

### 6.2 检查 Treap 的堆性质

对所有父子边 `p -> c`，检查：

```text
p.priority > c.priority
```

同时检查每个结点：

```text
size = 1 + size(left) + size(right)
```

### 6.3 检查红黑树性质

递归检查：

- 根是黑色；
- 父指针双向正确；
- 红结点的孩子都不是红色；
- 左右子树黑高相等。

本文代码中的 `RedBlackTree::check()` 已经实现了后三项。

### 6.4 与 `std::set` 随机对拍

让两种树执行同一串随机插入和删除，并不断比较：

```cpp
#include <cassert>
#include <random>
#include <set>

void differentialTest() {
    std::mt19937_64 rng(1234567);
    Treap treap;
    RedBlackTree rb;
    std::set<long long> reference;

    for (int step = 0; step < 200000; ++step) {
        long long key = static_cast<long long>(rng() % 2000) - 1000;
        bool doInsert = (rng() % 100) < 65;

        if (doInsert) {
            bool expected = reference.insert(key).second;
            assert(treap.insert(key) == expected);
            assert(rb.insert(key) == expected);
        } else {
            bool expected = reference.erase(key) != 0;
            assert(treap.erase(key) == expected);
            assert(rb.erase(key) == expected);
        }

        assert(treap.size() == static_cast<int>(reference.size()));
        assert(treap.check());
        assert(rb.check());
    }
}
```

随机对拍最容易抓住两类问题：

- 删除某个键后，父指针或子树关系已经错了，但当前搜索碰巧还能找到；
- 某种颜色/优先级组合下局部仍合法，整体黑高或大小字段已经不一致。

本文附带的代码也已按上述方式进行了 20 万次随机操作测试，并分别检查了 Treap 的升序唯一性和红黑树的结构性质。

## 7. 常见问题

### 是不是左右子树高度完全相同才叫平衡？

不是。红黑树允许左右高度不同，Treap 也不会刻意追求完全对称。平衡的目标是让 `h = O(log n)`，而不是让每个结点两侧高度相等。

### Treap 的优先级能不能直接使用键？

不行。这样优先级和键产生了确定关系，树的形状也会跟着键走，容易退化，并且失去 Treap 的随机平衡保证。优先级应独立于键生成。

### 为什么红黑树不直接把所有结点都染黑？

所有结点都黑时，不再有红红冲突，但黑高会随不同路径变化。一条长链和一条短支路上的黑色结点数不同，很快就会违反黑高相等的性质。红色结点的作用恰恰是允许局部“多长一层”，同时不增加黑高。

### 插入修复和删除修复需要背每种情况的图吗？

起初可以按图理解。熟练后应当记住两件事：

1. 当前哪条路径少了一层黑，或者哪里出现了红红相邻；
2. 哪种旋转把局部形状变成可以一次解决的标准形状。

红黑树的左右分支完全镜像。真正需要独立理解的是分支背后的目标，而不是十二张图。

### 递归 Treap 会不会爆栈？

正常情况下树高是 `O(log n)`，递归深度也在这个量级。但 Treap 存在退化到 `O(n)` 的理论可能，因此极端输入下递归仍可能很深。若使用环境栈空间很小，可以把递归改成显式栈，或改用旋转式 Treap。

### 什么时候应该直接用 `std::set`？

如果你的需求就是“插入、删除、查找、找前驱后继、按顺序遍历”，直接用标准库通常更安全，也经过大量工程检验。自己实现更适合学习、竞赛，或需要标准库没有暴露的结构能力。

## 结语

Treap 的核心是“一把键定顺序，一把随机数定形状”。它用概率换来了非常简洁的实现，代价是最坏情况没有确定性保证。

红黑树的核心是“颜色记录黑高，旋转恢复平衡”。它不需要随机数，能够保证最坏 `O(log n)`，代价是实现细节更多，尤其是删除修复。

如果一时记不住代码，不妨回到两个问题：

- 这棵树按什么规则排顺序？
- 当前操作破坏了什么不变式？

看懂这两个问题，旋转和变色就不再是一串孤立动作，而是为了让结构重新满足规则。
